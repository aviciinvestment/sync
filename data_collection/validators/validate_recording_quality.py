
import numpy as np

from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "raw"

ZERO_TOLERANCE = 1e-8

# Engineering screening thresholds.
# These are not validated NSL linguistic standards.

MAX_FRAME_GAP_WARNING_MS = 150
MAX_FRAME_GAP_ERROR_MS = 250

MIN_POSE_VISIBILITY = 0.5

MAX_OUT_OF_FRAME_WARNING_RATE = 0.05

WRIST_JUMP_WARNING = 0.15
WRIST_JUMP_ERROR = 0.30

MOVEMENT_REFERENCE_INTERVAL_MS = 100


# ==========================================
# BASIC HELPERS
# ==========================================

def scalar(data, key, default=None):

    if key not in data.files:
        return default

    try:
        return data[key].item()

    except (ValueError, AttributeError):
        return default


def detected_frames(array):

    if array.ndim < 2 or array.shape[0] == 0:
        return np.zeros(array.shape[0], dtype=bool)

    finite = np.isfinite(array)

    return np.any(
        finite & (np.abs(array) > ZERO_TOLERANCE),
        axis=tuple(range(1, array.ndim))
    )


def print_status(name, value, status):

    print(f"  [{status}] {name}: {value}")


# ==========================================
# FRAME BOUNDARY ANALYSIS
# ==========================================

def inspect_frame_boundaries(
    name,
    array,
    warn_on_outside=True
):

    print(f"\n{name} FRAME BOUNDARY ANALYSIS")

    if array.ndim < 3:

        print("  [SKIP] Unexpected array dimensions.")
        return []

    if array.shape[-1] < 2:

        print("  [SKIP] No usable x/y coordinates.")
        return []

    xy = array[..., :2]

    # One boolean value per landmark.
    finite = np.isfinite(xy).all(axis=-1)

    # One boolean value per frame.
    detected = np.any(
        finite & (
            np.abs(xy).sum(axis=-1) > ZERO_TOLERANCE
        ),
        axis=tuple(range(1, finite.ndim))
    )

    valid_xy = xy[finite]

    if valid_xy.size == 0:

        print("  [WARNING] No valid coordinates.")

        return [
            f"{name}: No valid coordinates found."
        ]

    outside = (
        (valid_xy[:, 0] < 0)
        | (valid_xy[:, 0] > 1)
        | (valid_xy[:, 1] < 0)
        | (valid_xy[:, 1] > 1)
    )

    outside_rate = np.mean(outside) * 100

    print(
        f"  Coordinates outside normalized frame: "
        f"{outside_rate:.2f}%"
    )

    print(
        f"  X range: "
        f"{valid_xy[:, 0].min():.3f} to "
        f"{valid_xy[:, 0].max():.3f}"
    )

    print(
        f"  Y range: "
        f"{valid_xy[:, 1].min():.3f} to "
        f"{valid_xy[:, 1].max():.3f}"
    )

    print(
        f"  Frames with valid landmarks: "
        f"{np.sum(detected)}/{len(detected)}"
    )

    warnings = []

    if outside_rate > MAX_OUT_OF_FRAME_WARNING_RATE * 100:

        if warn_on_outside:

            warnings.append(
                f"{name}: Some landmarks are outside "
                "the normalized image boundaries."
            )

            print_status(
                "Boundary check",
                "Review required",
                "WARNING"
            )

        else:

            print_status(
                "Boundary check",
                "Outside coordinates reported; "
                "not treated as automatic failure",
                "INFO"
            )

    else:

        print_status(
            "Boundary check",
            "Within screening threshold",
            "PASS"
        )

    return warnings


# ==========================================
# TRACKING COVERAGE
# ==========================================

def inspect_tracking(data, expected_hands):

    print("\nTRACKING COVERAGE ANALYSIS")

    warnings = []
    errors = []

    hands = data["hands"]

    if hands.ndim != 4 or hands.shape[1:] != (2, 21, 3):

        errors.append(
            "Unexpected hand landmark structure."
        )

        print(
            "  [ERROR] Expected hands shape "
            "(frames, 2, 21, 3)."
        )

        return warnings, errors

    total_frames = hands.shape[0]

    if total_frames == 0:

        errors.append(
            "Recording contains no frames."
        )

        return warnings, errors

    right = detected_frames(hands[:, 0])
    left = detected_frames(hands[:, 1])

    right_rate = np.mean(right) * 100
    left_rate = np.mean(left) * 100
    both_rate = np.mean(right & left) * 100

    print(f"  Right hand coverage: {right_rate:.1f}%")
    print(f"  Left hand coverage: {left_rate:.1f}%")
    print(f"  Both hands coverage: {both_rate:.1f}%")

    if expected_hands == 2:

        if both_rate < 90:

            errors.append(
                "Two-hand recording has less than 90% "
                "simultaneous hand coverage."
            )

        elif both_rate < 98:

            warnings.append(
                "Two-hand recording has some missing "
                "hand frames."
            )

    elif expected_hands == 1:

        if max(right_rate, left_rate) < 90:

            warnings.append(
                "Neither hand slot has sufficient coverage."
            )

        if min(right_rate, left_rate) > 10:

            warnings.append(
                "Both hand slots have substantial coverage "
                "despite a one-hand recording. Check whether "
                "the sign genuinely uses one hand."
            )

    else:

        warnings.append(
            "Expected hand count is missing or invalid."
        )

    # Face tracking

    if "face" in data.files:

        face = data["face"]

        if (
            face.ndim < 2
            or face.shape[0] != total_frames
        ):

            warnings.append(
                "Face array has an unexpected structure."
            )

        else:

            face_detected = detected_frames(face)
            face_rate = np.mean(face_detected) * 100

            print(
                f"  Face coverage: {face_rate:.1f}%"
            )

            if face_rate < 90:

                warnings.append(
                    "Face tracking coverage is below 90%."
                )

    else:

        warnings.append(
            "Face landmarks are missing."
        )

    # Pose tracking

    if "pose" in data.files:

        pose = data["pose"]

        if (
            pose.ndim == 3
            and pose.shape[1:] == (33, 4)
            and pose.shape[0] == total_frames
        ):

            visibility = pose[:, :, 3]

            visible_landmarks = (
                np.isfinite(visibility)
                & (visibility >= MIN_POSE_VISIBILITY)
            )

            visible_per_frame = np.mean(
                visible_landmarks,
                axis=1
            )

            pose_rate = np.mean(
                visible_per_frame >= 0.5
            ) * 100

            print(
                f"  Frames with at least 50% "
                f"visible pose landmarks: {pose_rate:.1f}%"
            )

            if pose_rate < 90:

                warnings.append(
                    "Pose visibility is below the "
                    "90% screening threshold."
                )

        else:

            warnings.append(
                "Pose array has an unexpected shape."
            )

    else:

        warnings.append(
            "Pose landmarks are missing."
        )

    return warnings, errors


# ==========================================
# TIMESTAMP QUALITY
# ==========================================

def inspect_timing(data):

    print("\nTIMING QUALITY ANALYSIS")

    warnings = []
    errors = []

    if "timestamps" not in data.files:

        errors.append(
            "Timestamp array is missing."
        )

        return warnings, errors

    timestamps = data["timestamps"]

    if timestamps.ndim != 1 or len(timestamps) < 2:

        errors.append(
            "Invalid or insufficient timestamps."
        )

        return warnings, errors

    if not np.issubdtype(
        timestamps.dtype,
        np.number
    ):

        errors.append(
            "Timestamps must be numeric."
        )

        return warnings, errors

    if not np.isfinite(timestamps).all():

        errors.append(
            "Timestamps contain invalid values."
        )

        return warnings, errors

    differences = np.diff(timestamps)

    if not np.all(differences > 0):

        errors.append(
            "Timestamps are not strictly increasing."
        )

        return warnings, errors

    duration = (
        timestamps[-1] - timestamps[0]
    ) / 1000.0

    if duration <= 0:

        errors.append(
            "Recording duration is invalid."
        )

        return warnings, errors

    fps = (len(timestamps) - 1) / duration
    maximum_gap = np.max(differences)

    print(f"  Duration: {duration:.2f} seconds")
    print(f"  Approximate FPS: {fps:.2f}")

    print(
        f"  Average frame interval: "
        f"{np.mean(differences):.2f} ms"
    )

    print(
        f"  Maximum frame gap: "
        f"{maximum_gap:.2f} ms"
    )

    if maximum_gap > MAX_FRAME_GAP_ERROR_MS:

        errors.append(
            "Maximum frame gap exceeds "
            f"{MAX_FRAME_GAP_ERROR_MS} ms."
        )

    elif maximum_gap > MAX_FRAME_GAP_WARNING_MS:

        warnings.append(
            "Maximum frame gap exceeds "
            f"{MAX_FRAME_GAP_WARNING_MS} ms."
        )

    return warnings, errors


# ==========================================
# MOVEMENT CONTINUITY
# ==========================================

def inspect_movement(data):

    print("\nMOVEMENT CONTINUITY ANALYSIS")

    warnings = []
    errors = []

    hands = data["hands"]
    timestamps = data["timestamps"]

    if hands.ndim != 4 or hands.shape[1:] != (2, 21, 3):

        warnings.append(
            "Cannot calculate wrist movement: "
            "unexpected hand array shape."
        )

        return warnings, errors

    if len(timestamps) != hands.shape[0]:

        warnings.append(
            "Cannot calculate wrist movement: "
            "timestamp and hand frame counts differ."
        )

        return warnings, errors

    if len(timestamps) < 3:

        warnings.append(
            "Insufficient frames for movement analysis."
        )

        return warnings, errors

    # Landmark 0 is the wrist.
    # Slot 0 = right, slot 1 = left.

    for slot, hand_name in [
        (0, "Right"),
        (1, "Left")
    ]:

        wrists = hands[:, slot, 0, :2]

        valid = (
            np.isfinite(wrists).all(axis=1)
            & (
                np.abs(wrists).sum(axis=1)
                > ZERO_TOLERANCE
            )
        )

        valid_indices = np.where(valid)[0]

        if len(valid_indices) < 3:

            print(
                f"  {hand_name} wrist: "
                "Insufficient valid tracking."
            )

            continue

        consecutive = (
            np.diff(valid_indices) == 1
        )

        current = valid_indices[1:][consecutive]
        previous = valid_indices[:-1][consecutive]

        if len(current) == 0:

            print(
                f"  {hand_name} wrist: "
                "No consecutive valid frames."
            )

            continue

        distances = np.linalg.norm(
            wrists[current] - wrists[previous],
            axis=1
        )

        intervals = (
            timestamps[current] - timestamps[previous]
        ).astype(float)

        valid_intervals = intervals > 0

        distances = distances[valid_intervals]
        intervals = intervals[valid_intervals]

        if len(distances) == 0:
            continue

        normalized_movement = (
            distances
            * MOVEMENT_REFERENCE_INTERVAL_MS
            / intervals
        )

        median_jump = np.median(normalized_movement)

        percentile_95 = np.percentile(
            normalized_movement,
            95
        )

        maximum_jump = np.max(normalized_movement)

        print(
            f"  {hand_name} wrist median movement "
            f"per 100 ms: {median_jump:.4f}"
        )

        print(
            f"  {hand_name} wrist 95th percentile "
            f"per 100 ms: {percentile_95:.4f}"
        )

        print(
            f"  {hand_name} wrist maximum movement "
            f"per 100 ms: {maximum_jump:.4f}"
        )

        # Movement anomalies are warnings, not proof
        # of corrupt tracking.

        if percentile_95 > WRIST_JUMP_ERROR:

            warnings.append(
                f"{hand_name} wrist has unusually large "
                "movement. Inspect for tracking jumps "
                "or rapid signing."
            )

        elif percentile_95 > WRIST_JUMP_WARNING:

            warnings.append(
                f"{hand_name} wrist movement is high. "
                "Review visually if possible."
            )

    return warnings, errors


# ==========================================
# RECORDING INSPECTION
# ==========================================

def inspect_file(file_path):

    print("\n" + "=" * 65)

    print(
        f"RECORDING: {file_path.relative_to(DATA_DIR)}"
    )

    print("=" * 65)

    warnings = []
    errors = []

    try:

        with np.load(
            file_path,
            allow_pickle=False
        ) as data:

            required = [
                "hands",
                "face",
                "pose",
                "timestamps"
            ]

            missing = [
                key for key in required
                if key not in data.files
            ]

            if missing:

                errors.append(
                    f"Missing required fields: {missing}"
                )

                print(
                    "  Missing fields:",
                    missing
                )

                return warnings, errors

            expected_hands = scalar(
                data,
                "expected_hands"
            )

            if expected_hands is not None:

                try:

                    expected_hands = int(expected_hands)

                except (ValueError, TypeError):

                    expected_hands = None

            print(
                f"  Sign label: "
                f"{scalar(data, 'label', 'Unknown')}"
            )

            print(
                f"  Signer ID: "
                f"{scalar(data, 'signer_id', 'Unknown')}"
            )

            print(
                f"  Expected hands: {expected_hands}"
            )

            print(
                f"  Frames: {len(data['timestamps'])}"
            )

            # Numeric integrity

            print("\nNUMERIC INTEGRITY")

            numeric_valid = True

            for key in required:

                array = data[key]

                if not np.issubdtype(
                    array.dtype,
                    np.number
                ):

                    errors.append(
                        f"{key} is not numeric."
                    )

                    numeric_valid = False

                elif not np.isfinite(array).all():

                    errors.append(
                        f"{key} contains NaN or infinity."
                    )

                    numeric_valid = False

                else:

                    print(
                        f"  [PASS] {key}: finite values"
                    )

            # Frame-count consistency

            frame_count = len(data["timestamps"])

            for key in ["hands", "face", "pose"]:

                if data[key].ndim == 0:

                    errors.append(
                        f"{key} has no frame dimension."
                    )

                    continue

                if data[key].shape[0] != frame_count:

                    errors.append(
                        f"{key} frame count does not "
                        "match timestamps."
                    )

            if not numeric_valid:

                print(
                    "  [WARNING] Some arrays failed "
                    "numeric integrity checks."
                )

            # Continue only if numeric integrity passes.

            if numeric_valid:

                # Frame boundaries

                warnings.extend(
                    inspect_frame_boundaries(
                        "Hands",
                        data["hands"],
                        warn_on_outside=True
                    )
                )

                warnings.extend(
                    inspect_frame_boundaries(
                        "Face",
                        data["face"],
                        warn_on_outside=True
                    )
                )

                warnings.extend(
                    inspect_frame_boundaries(
                        "Pose",
                        data["pose"],
                        warn_on_outside=False
                    )
                )

                # Tracking

                tracking_warnings, tracking_errors = (
                    inspect_tracking(
                        data,
                        expected_hands
                    )
                )

                warnings.extend(tracking_warnings)
                errors.extend(tracking_errors)

                # Timing

                timing_warnings, timing_errors = (
                    inspect_timing(data)
                )

                warnings.extend(timing_warnings)
                errors.extend(timing_errors)

                # Movement

                movement_warnings, movement_errors = (
                    inspect_movement(data)
                )

                warnings.extend(movement_warnings)
                errors.extend(movement_errors)

    except Exception as error:

        errors.append(
            f"Could not inspect recording: {error}"
        )

    # Final result

    print("\nQUALITY SCREENING RESULT")

    if errors:

        print(
            "  [FAIL] Recording requires correction or review."
        )

        for error in errors:
            print(f"    ERROR: {error}")

    elif warnings:

        print(
            "  [REVIEW] Recording has warnings."
        )

        for warning in warnings:
            print(f"    WARNING: {warning}")

    else:

        print(
            "  [PASS] No technical screening issues detected."
        )

    print(
        "\n  Note: A technical pass does not establish "
        "linguistic correctness."
    )

    return warnings, errors


# ==========================================
# MAIN
# ==========================================

def main():

    print("\n================================")
    print(" NSL RECORDING QUALITY VALIDATOR")
    print("================================")

    if not DATA_DIR.exists():

        print(
            f"Data directory not found: {DATA_DIR}"
        )

        return

    files = sorted(
        DATA_DIR.rglob("*.npz")
    )

    if not files:

        print("No NPZ recordings found.")
        return

    print(
        f"\nRecordings found: {len(files)}"
    )

    total_warnings = 0
    total_errors = 0

    for file_path in files:

        warnings, errors = inspect_file(
            file_path
        )

        total_warnings += len(warnings)
        total_errors += len(errors)

    print("\n" + "=" * 65)

    print("QUALITY VALIDATION SUMMARY")

    print("=" * 65)

    print(
        f"Total recordings: {len(files)}"
    )

    print(
        f"Total warnings: {total_warnings}"
    )

    print(
        f"Total errors: {total_errors}"
    )

    print("\nVALIDATION COMPLETE")


if __name__ == "__main__":
    main()
