
import json
import numpy as np

from pathlib import Path, PurePosixPath
from collections import Counter


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "raw"

METADATA_FILE = (
    PROJECT_ROOT / "data" / "metadata" / "recordings.jsonl"
)

DICTIONARY_FILE = (
    PROJECT_ROOT / "data" / "metadata" / "sign_dictionary.json"
)

ZERO_TOLERANCE = 1e-8


# ==========================================
# PATH HELPERS
# ==========================================

def normalize_path(path):

    return str(
        PurePosixPath(str(path).replace("\\", "/"))
    )


# ==========================================
# METADATA MANAGEMENT
# ==========================================

def load_recording_metadata():

    metadata_index = {}

    print("\nMETADATA DATABASE")

    if not METADATA_FILE.exists():

        print("  WARNING: recordings.jsonl not found.")
        return metadata_index

    malformed_lines = 0
    duplicate_paths = 0
    duplicate_recording_ids = 0

    seen_recording_ids = set()

    with open(
        METADATA_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        for line_number, line in enumerate(file, start=1):

            line = line.strip()

            if not line:
                continue

            try:

                record = json.loads(line)

                file_path = record.get("file_path")

                if not file_path:

                    print(
                        f"  WARNING: Missing file_path "
                        f"on line {line_number}."
                    )

                    continue

                normalized_path = normalize_path(
                    file_path
                )

                if normalized_path in metadata_index:

                    duplicate_paths += 1

                    print(
                        f"  ERROR: Duplicate metadata path "
                        f"on line {line_number}: "
                        f"{normalized_path}"
                    )

                recording_id = record.get("recording_id")

                if recording_id:

                    if recording_id in seen_recording_ids:

                        duplicate_recording_ids += 1

                        print(
                            f"  ERROR: Duplicate recording ID: "
                            f"{recording_id}"
                        )

                    seen_recording_ids.add(recording_id)

                metadata_index[normalized_path] = record

            except json.JSONDecodeError:

                malformed_lines += 1

                print(
                    f"  WARNING: Invalid JSON on line "
                    f"{line_number}."
                )

    print(
        f"  Loaded metadata records: {len(metadata_index)}"
    )

    if malformed_lines:
        print(f"  Malformed entries: {malformed_lines}")

    if duplicate_paths:
        print(f"  Duplicate paths: {duplicate_paths}")

    if duplicate_recording_ids:
        print(
            f"  Duplicate recording IDs: "
            f"{duplicate_recording_ids}"
        )

    return metadata_index


def get_metadata_for_file(file_path, metadata_index):

    try:

        relative_path = file_path.relative_to(
            PROJECT_ROOT / "data"
        )

        normalized_path = normalize_path(
            relative_path.as_posix()
        )

        return metadata_index.get(normalized_path)

    except ValueError:

        return None


# ==========================================
# SIGN DICTIONARY
# ==========================================

def load_sign_dictionary():

    dictionary_index = {}

    print("\nSIGN DICTIONARY")

    if not DICTIONARY_FILE.exists():

        print(
            "  WARNING: sign_dictionary.json not found."
        )

        return dictionary_index

    try:

        with open(
            DICTIONARY_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            dictionary = json.load(file)

    except (json.JSONDecodeError, OSError) as error:

        print(
            f"  ERROR: Could not load sign dictionary: {error}"
        )

        return dictionary_index

    signs = dictionary.get("signs", [])

    if not isinstance(signs, list):

        print(
            "  ERROR: Dictionary 'signs' field must be a list."
        )

        return dictionary_index

    duplicate_ids = []

    for sign in signs:

        if not isinstance(sign, dict):
            continue

        sign_id = sign.get("sign_id")

        if not sign_id:
            continue

        if sign_id in dictionary_index:

            duplicate_ids.append(sign_id)
            continue

        dictionary_index[sign_id] = sign

    print(
        f"  Dictionary version: "
        f"{dictionary.get('dictionary_version', 'Unknown')}"
    )

    print(
        f"  Language: "
        f"{dictionary.get('language', 'Unknown')}"
    )

    print(
        f"  Loaded sign entries: {len(dictionary_index)}"
    )

    if duplicate_ids:

        print(
            "  ERROR: Duplicate dictionary sign IDs:"
        )

        for sign_id in duplicate_ids:
            print(f"    {sign_id}")

    return dictionary_index


# ==========================================
# CROSS-REFERENCE VALIDATION
# ==========================================

def validate_cross_references(
    data,
    metadata,
    dictionary_index
):

    print("\n  CROSS-REFERENCE VALIDATION")

    errors = []

    if metadata is None:

        errors.append(
            "No matching JSONL metadata record."
        )

        print("    [ERROR] Metadata record missing.")

        return errors

    metadata_sign_id = metadata.get("sign_id")

    npz_sign_id = scalar(
        data,
        "sign_id"
    )

    recording_id = metadata.get("recording_id")

    metadata_label = metadata.get("label")

    npz_label = scalar(
        data,
        "label"
    )

    print(
        f"    Recording ID: {recording_id}"
    )

    print(
        f"    Metadata sign ID: {metadata_sign_id}"
    )

    print(
        f"    NPZ sign ID: {npz_sign_id}"
    )

    # --------------------------------------
    # SIGN ID CHECKS
    # --------------------------------------

    if not metadata_sign_id:

        errors.append(
            "JSONL metadata is missing sign_id."
        )

    if not npz_sign_id:

        errors.append(
            "NPZ file is missing sign_id."
        )

    if (
        metadata_sign_id is not None
        and npz_sign_id is not None
        and str(metadata_sign_id) != str(npz_sign_id)
    ):

        errors.append(
            "Sign ID mismatch between NPZ and JSONL."
        )

    # --------------------------------------
    # DICTIONARY LOOKUP
    # --------------------------------------

    if not metadata_sign_id:

        print(
            "    Dictionary lookup skipped: "
            "metadata sign_id is missing."
        )

    elif metadata_sign_id not in dictionary_index:

        errors.append(
            f"Sign ID {metadata_sign_id} "
            "does not exist in sign_dictionary.json."
        )

    else:

        sign = dictionary_index[metadata_sign_id]

        dictionary_gloss = sign.get("gloss")

        print(
            f"    Dictionary sign: {metadata_sign_id}"
        )

        print(
            f"    Dictionary gloss: {dictionary_gloss}"
        )

        if (
            metadata_label is not None
            and dictionary_gloss is not None
            and str(metadata_label) != str(dictionary_gloss)
        ):

            errors.append(
                "Dictionary gloss does not match JSONL label."
            )

        if (
            npz_label is not None
            and dictionary_gloss is not None
            and str(npz_label) != str(dictionary_gloss)
        ):

            errors.append(
                "Dictionary gloss does not match NPZ label."
            )

        # ----------------------------------
        # RECORDING ID REFERENCE
        # ----------------------------------

        recording_ids = sign.get(
            "recording_ids",
            []
        )

        if not isinstance(recording_ids, list):

            errors.append(
                "Dictionary recording_ids must be a list."
            )

        elif not recording_id:

            errors.append(
                "JSONL metadata is missing recording_id."
            )

        elif recording_id not in recording_ids:

            errors.append(
                "Recording ID is not listed in "
                "the dictionary entry."
            )

        else:

            print(
                "    Recording ID reference: valid"
            )

        # ----------------------------------
        # SIGNER REFERENCE
        # ----------------------------------

        signer_ids = sign.get(
            "signer_ids",
            []
        )

        metadata_signer = metadata.get("signer_id")

        if (
            metadata_signer
            and isinstance(signer_ids, list)
            and metadata_signer not in signer_ids
        ):

            errors.append(
                "Signer ID is not listed in "
                "the dictionary entry."
            )

        # ----------------------------------
        # LINGUISTIC REVIEW STATUS
        # ----------------------------------

        linguistic_review = sign.get(
            "linguistic_review",
            {}
        )

        review_status = linguistic_review.get(
            "status",
            "unknown"
        )

        print(
            f"    Linguistic review status: {review_status}"
        )

        if review_status != "approved":

            print(
                "    NOTE: Sign has not received "
                "linguistic approval."
            )

    # --------------------------------------
    # FINAL RESULT
    # --------------------------------------

    if errors:

        print("    CROSS-REFERENCE ERRORS:")

        for error in errors:

            print(
                f"      [ERROR] {error}"
            )

    else:

        print(
            "    All cross-references passed."
        )

    return errors


# ==========================================
# METADATA DISPLAY
# ==========================================

def inspect_metadata(record):

    print("\n  RECORDING METADATA")

    if record is None:

        print(
            "    WARNING: No matching JSONL metadata record."
        )

        return

    fields = [
        ("Recording ID", "recording_id"),
        ("Signer ID", "signer_id"),
        ("Sign ID", "sign_id"),
        ("Label / Gloss", "label"),
        ("Category", "category"),
        ("Repetition", "repetition"),
        ("Recording type", "recording_type"),
        ("Recording status", "recording_status"),
        ("Technical quality status", "quality_status"),
        ("Reviewer ID", "reviewer_id"),
        ("Frames in metadata", "frames"),
        ("Recording FPS", "recording_fps"),
        ("Recorded at", "recorded_at"),
    ]

    for display_name, key in fields:

        value = record.get(key)

        if value is not None:

            print(
                f"    {display_name}: {value}"
            )

    print("\n    STORED DETECTION RATES")

    rate_fields = [
        ("Right hand", "right_detection_rate"),
        ("Left hand", "left_detection_rate"),
        ("Both hands", "both_detection_rate"),
        ("Face", "face_detection_rate"),
        ("Pose", "pose_detection_rate"),
        ("Ambiguous frames", "ambiguous_frame_rate"),
    ]

    for display_name, key in rate_fields:

        if key in record:

            try:

                print(
                    f"      {display_name}: "
                    f"{float(record[key]) * 100:.1f}%"
                )

            except (TypeError, ValueError):

                print(
                    f"      {display_name}: "
                    f"Invalid value ({record[key]})"
                )

    if record.get("quality_status") == "approved":

        print(
            "\n    Technical approval recorded."
        )

    else:

        print(
            "\n    WARNING: Technical approval "
            "is not complete."
        )

    if record.get("reviewer_id") is None:

        print(
            "    NOTE: No reviewer ID recorded. "
            "Independent linguistic validation "
            "remains separate."
        )


# ==========================================
# HELPERS
# ==========================================

def scalar(data, key, default=None):

    if key not in data.files:
        return default

    try:

        return data[key].item()

    except (ValueError, AttributeError):

        return default


def check_numeric_array(name, array):

    if not np.issubdtype(array.dtype, np.number):

        print(
            f"    {name}: non-numeric data ({array.dtype})"
        )

        return

    has_nan = bool(np.isnan(array).any())

    has_inf = bool(np.isinf(array).any())

    print(f"    Shape: {array.shape}")

    print(f"    Data type: {array.dtype}")

    print(f"    Contains NaN: {has_nan}")

    print(f"    Contains infinity: {has_inf}")

    if array.size > 0 and np.isfinite(array).any():

        finite_values = array[np.isfinite(array)]

        print(
            f"    Value range: "
            f"{finite_values.min():.5f} to "
            f"{finite_values.max():.5f}"
        )


def frame_detection_mask(array):

    if array.ndim < 2:

        return np.zeros(
            array.shape[0],
            dtype=bool
        )

    finite = np.isfinite(array)

    detected = np.any(
        finite & (np.abs(array) > ZERO_TOLERANCE),
        axis=tuple(range(1, array.ndim))
    )

    return detected


# ==========================================
# HAND ANALYSIS
# ==========================================

def inspect_hands(hands, expected_hands=None):

    print("\n  HAND ANALYSIS")

    if hands.ndim == 4:

        total_frames = hands.shape[0]

        if hands.shape[1:] != (2, 21, 3):

            print(
                f"    WARNING: Unexpected hand shape: "
                f"{hands.shape}"
            )

        if total_frames == 0:

            print("    No frames available.")
            return

        right_detected = frame_detection_mask(
            hands[:, 0]
        )

        left_detected = frame_detection_mask(
            hands[:, 1]
        )

        right_coverage = np.mean(right_detected) * 100

        left_coverage = np.mean(left_detected) * 100

        both_detected = right_detected & left_detected

        both_coverage = np.mean(both_detected) * 100

        neither_detected = ~(
            right_detected | left_detected
        )

        print(
            f"    Right hand (slot 0) coverage: "
            f"{right_coverage:.1f}%"
        )

        print(
            f"    Left hand (slot 1) coverage: "
            f"{left_coverage:.1f}%"
        )

        print(
            f"    Both hands coverage: "
            f"{both_coverage:.1f}%"
        )

        print(
            f"    Neither hand detected: "
            f"{np.mean(neither_detected) * 100:.1f}%"
        )

        print(
            f"    Right hand missing frames: "
            f"{np.sum(~right_detected)}/{total_frames}"
        )

        print(
            f"    Left hand missing frames: "
            f"{np.sum(~left_detected)}/{total_frames}"
        )

        if expected_hands == 2 and both_coverage < 100:

            print(
                "    WARNING: Two hands were expected, "
                "but some frames do not contain both hands."
            )

        elif expected_hands == 1:

            print(
                "    NOTE: One-hand sign annotation. "
                "Check that the recording contains no "
                "unintended second-hand activity."
            )

    elif hands.ndim == 3:

        detected = frame_detection_mask(hands)

        coverage = (
            np.mean(detected) * 100
            if len(detected) else 0
        )

        print(
            f"    Single-hand coverage: {coverage:.1f}%"
        )

    else:

        print(
            f"    Unrecognized hand array dimensions: "
            f"{hands.ndim}"
        )


# ==========================================
# TIMESTAMP ANALYSIS
# ==========================================

def inspect_timestamps(timestamps):

    print("\n  TIMESTAMP ANALYSIS")

    if timestamps.ndim != 1 or len(timestamps) == 0:

        print(
            "    Invalid or empty timestamp array."
        )

        return

    differences = np.diff(timestamps)

    strictly_increasing = bool(
        np.all(differences > 0)
    )

    print(
        f"    Timestamps strictly increasing: "
        f"{strictly_increasing}"
    )

    print(
        f"    Total timestamps: {len(timestamps)}"
    )

    if len(timestamps) > 1:

        duration = (
            timestamps[-1] - timestamps[0]
        ) / 1000.0

        print(
            f"    Recorded duration: {duration:.2f} seconds"
        )

        if duration > 0:

            fps = (len(timestamps) - 1) / duration

            print(
                f"    Approximate FPS: {fps:.2f}"
            )

            print(
                f"    Average frame interval: "
                f"{np.mean(differences):.2f} ms"
            )

            print(
                f"    Maximum frame gap: "
                f"{np.max(differences):.2f} ms"
            )

            print(
                f"    Minimum frame interval: "
                f"{np.min(differences):.2f} ms"
            )

        if not strictly_increasing:

            print(
                "    WARNING: Duplicate or decreasing "
                "timestamps found."
            )


# ==========================================
# DETECTION STATISTICS
# ==========================================

def inspect_detection_statistics(data):

    print("\n  STORED DETECTION STATISTICS")

    fields = {
        "Right hand": [
            "right_hand_detection_rate",
            "right_detection_rate"
        ],
        "Left hand": [
            "left_hand_detection_rate",
            "left_detection_rate"
        ],
        "Both hands": [
            "both_detection_rate"
        ],
        "Face": [
            "face_detection_rate"
        ],
        "Pose": [
            "pose_detection_rate"
        ]
    }

    found_any = False

    for label, possible_keys in fields.items():

        for key in possible_keys:

            if key in data.files:

                try:

                    rate = float(data[key].item())

                    print(
                        f"    {label}: {rate * 100:.1f}% "
                        f"(field: {key})"
                    )

                except (TypeError, ValueError):

                    print(
                        f"    {label}: Invalid value "
                        f"(field: {key})"
                    )

                found_any = True
                break

    if not found_any:

        print(
            "    No stored detection statistics found."
        )


# ==========================================
# COLLECTOR DIAGNOSTICS
# ==========================================

def inspect_diagnostics(data):

    print("\n  COLLECTOR DIAGNOSTICS")

    for field in [
        "schema_version",
        "recording_fps",
        "input_frame_mirrored",
        "diagnostic_only"
    ]:

        value = scalar(data, field)

        if value is not None:

            print(
                f"    {field}: {value}"
            )

    if "fallback_frames" in data.files:

        fallback = data["fallback_frames"]

        if fallback.size:

            fallback_rate = np.mean(fallback) * 100

            print(
                f"    Fallback usage: {fallback_rate:.1f}% "
                f"({np.sum(fallback)}/{len(fallback)} frames)"
            )

    if "raw_hand_counts" in data.files:

        counts = data["raw_hand_counts"]

        if counts.size:

            print(
                f"    Frames with 0 raw hands: "
                f"{np.sum(counts == 0)}"
            )

            print(
                f"    Frames with 1 raw hand: "
                f"{np.sum(counts == 1)}"
            )

            print(
                f"    Frames with 2 raw hands: "
                f"{np.sum(counts == 2)}"
            )

            other = np.sum(counts > 2)

            if other:

                print(
                    f"    Frames with more than 2 raw hands: "
                    f"{other}"
                )

    if "ambiguous_frames" in data.files:

        ambiguous = data["ambiguous_frames"]

        if ambiguous.size:

            print(
                f"    Ambiguous frames: "
                f"{np.sum(ambiguous)}/{len(ambiguous)} "
                f"({np.mean(ambiguous) * 100:.1f}%)"
            )

    if "assignment_methods" in data.files:

        methods, counts = np.unique(
            data["assignment_methods"],
            return_counts=True
        )

        print("    Assignment methods:")

        for method, count in zip(methods, counts):

            print(
                f"      {method}: {count} frames"
            )


# ==========================================
# STRUCTURAL VALIDATION
# ==========================================

def validate_recording(data, metadata):

    print("\n  DATA INTEGRITY CHECKS")

    errors = []

    warnings = []

    expected_shapes = {
        "hands": (2, 21, 3),
        "face": (478, 3),
        "blendshapes": (52,),
        "pose": (33, 4)
    }

    frame_counts = {}

    for key, expected_shape in expected_shapes.items():

        if key not in data.files:

            warnings.append(
                f"Missing field: {key}"
            )

            continue

        array = data[key]

        if array.ndim != len(expected_shape) + 1:

            errors.append(
                f"{key} has unexpected dimensions: "
                f"{array.shape}"
            )

            continue

        if array.shape[1:] != expected_shape:

            errors.append(
                f"{key} has unexpected shape {array.shape}"
            )

            continue

        frame_counts[key] = array.shape[0]

        if not np.isfinite(array).all():

            errors.append(
                f"{key} contains NaN or infinity."
            )

    if "timestamps" in data.files:

        timestamps = data["timestamps"]

        frame_counts["timestamps"] = len(timestamps)

        if timestamps.ndim != 1:

            errors.append(
                "Timestamps must be a one-dimensional array."
            )

        elif not np.issubdtype(
            timestamps.dtype,
            np.number
        ):

            errors.append(
                "Timestamps must contain numeric values."
            )

        elif not np.isfinite(timestamps).all():

            errors.append(
                "Timestamps contain NaN or infinity."
            )

        elif not np.all(np.diff(timestamps) > 0):

            errors.append(
                "Timestamps are not strictly increasing."
            )

    else:

        warnings.append(
            "Missing field: timestamps"
        )

    if frame_counts:

        unique_counts = set(frame_counts.values())

        if len(unique_counts) > 1:

            errors.append(
                f"Frame count mismatch: {frame_counts}"
            )

    if metadata is not None:

        metadata_frames = metadata.get("frames")

        if metadata_frames is not None and frame_counts:

            actual_frames = next(
                iter(frame_counts.values())
            )

            if int(metadata_frames) != actual_frames:

                errors.append(
                    f"Metadata reports {metadata_frames} frames, "
                    f"but NPZ contains {actual_frames}."
                )

        metadata_label = metadata.get("label")

        npz_label = scalar(data, "label")

        if (
            metadata_label is not None
            and npz_label is not None
            and str(metadata_label) != str(npz_label)
        ):

            errors.append(
                "Label mismatch between NPZ and JSONL."
            )

        metadata_signer = metadata.get("signer_id")

        npz_signer = scalar(data, "signer_id")

        if (
            metadata_signer is not None
            and npz_signer is not None
            and str(metadata_signer) != str(npz_signer)
        ):

            errors.append(
                "Signer ID mismatch between NPZ and JSONL."
            )

    if errors:

        print("    ERRORS:")

        for error in errors:

            print(
                f"      [ERROR] {error}"
            )

    if warnings:

        print("    WARNINGS:")

        for warning in warnings:

            print(
                f"      [WARNING] {warning}"
            )

    if not errors and not warnings:

        print(
            "    All structural integrity checks passed."
        )

    return errors, warnings


# ==========================================
# REVERSE DICTIONARY VALIDATION
# ==========================================

def validate_dictionary_references(
    metadata_index,
    dictionary_index
):

    print("\nDICTIONARY REVERSE-REFERENCE VALIDATION")

    errors = []

    metadata_recording_ids = {
        record.get("recording_id")
        for record in metadata_index.values()
        if record.get("recording_id")
    }

    for sign_id, sign in dictionary_index.items():

        recording_ids = sign.get(
            "recording_ids",
            []
        )

        if not isinstance(recording_ids, list):

            errors.append(
                f"{sign_id}: recording_ids must be a list."
            )

            continue

        duplicates = [
            recording_id
            for recording_id, count in Counter(
                recording_ids
            ).items()
            if count > 1
        ]

        for recording_id in duplicates:

            errors.append(
                f"{sign_id}: duplicate recording ID "
                f"{recording_id} in dictionary."
            )

        for recording_id in recording_ids:

            if recording_id not in metadata_recording_ids:

                errors.append(
                    f"{sign_id}: dictionary references "
                    f"missing metadata recording "
                    f"{recording_id}."
                )

    if errors:

        for error in errors:

            print(
                f"  [ERROR] {error}"
            )

    else:

        print(
            "  All dictionary recording references are valid."
        )

    return errors


# ==========================================
# INSPECT ONE RECORDING
# ==========================================

def inspect_recording(
    file_path,
    metadata_index,
    dictionary_index
):

    print("\n" + "=" * 65)

    print(
        f"FILE: {file_path.relative_to(DATA_DIR)}"
    )

    print("=" * 65)

    try:

        with np.load(
            file_path,
            allow_pickle=False
        ) as data:

            keys = data.files

            print("\n  AVAILABLE FIELDS:")

            print("   ", ", ".join(keys))

            metadata = get_metadata_for_file(
                file_path,
                metadata_index
            )

            inspect_metadata(metadata)

            label = scalar(data, "label")

            if label is not None:

                print(
                    "\n  NPZ LABEL:",
                    str(label)
                )

            signer_id = scalar(data, "signer_id")

            if signer_id is not None:

                print(
                    "  NPZ SIGNER ID:",
                    str(signer_id)
                )

            sign_id = scalar(data, "sign_id")

            if sign_id is not None:

                print(
                    "  NPZ SIGN ID:",
                    str(sign_id)
                )

            expected_hands = scalar(
                data,
                "expected_hands"
            )

            if expected_hands is not None:

                expected_hands = int(expected_hands)

                print(
                    "  Expected hands:",
                    expected_hands
                )

            diagnostic_only = scalar(
                data,
                "diagnostic_only"
            )

            if diagnostic_only is not None:

                print(
                    "  Diagnostic only:",
                    bool(diagnostic_only)
                )

            for key in keys:

                array = data[key]

                if array.ndim == 0:
                    continue

                print(
                    f"\n  FIELD: {key}"
                )

                check_numeric_array(
                    key,
                    array
                )

            if "hands" in keys:

                inspect_hands(
                    data["hands"],
                    expected_hands
                )

            elif "landmarks" in keys:

                inspect_hands(
                    data["landmarks"],
                    expected_hands
                )

            if "face" in keys:

                face = data["face"]

                if face.ndim >= 3:

                    detected = frame_detection_mask(
                        face
                    )

                    coverage = (
                        np.mean(detected) * 100
                        if len(detected) else 0
                    )

                    print(
                        f"\n  Face coverage: {coverage:.1f}%"
                    )

            if "pose" in keys:

                pose = data["pose"]

                if pose.ndim >= 3:

                    detected = frame_detection_mask(
                        pose
                    )

                    coverage = (
                        np.mean(detected) * 100
                        if len(detected) else 0
                    )

                    print(
                        f"  Pose coverage: {coverage:.1f}%"
                    )

            if "timestamps" in keys:

                inspect_timestamps(
                    data["timestamps"]
                )

            inspect_detection_statistics(data)

            inspect_diagnostics(data)

            errors, warnings = validate_recording(
                data,
                metadata
            )

            cross_reference_errors = (
                validate_cross_references(
                    data,
                    metadata,
                    dictionary_index
                )
            )

            errors.extend(cross_reference_errors)

            print("\n  FINAL RECORDING RESULT")

            if errors:

                print(
                    "    [FAIL] Validation errors found."
                )

            elif warnings:

                print(
                    "    [WARNING] Recording has items "
                    "requiring attention."
                )

            else:

                print(
                    "    [PASS] Structural and "
                    "cross-reference checks passed."
                )

            if metadata is None:

                print(
                    "    [WARNING] Metadata record is missing."
                )

    except Exception as error:

        print(
            f"\n  ERROR INSPECTING FILE: {error}"
        )


# ==========================================
# MAIN
# ==========================================

def main():

    print("\n================================")
    print(" NSL DATASET INSPECTOR v5")
    print("================================")

    if not DATA_DIR.exists():

        print(
            f"\nData directory does not exist: {DATA_DIR}"
        )

        return

    metadata_index = load_recording_metadata()

    dictionary_index = load_sign_dictionary()

    files = sorted(
        DATA_DIR.rglob("*.npz")
    )

    print(
        f"\nTotal saved recordings: {len(files)}"
    )

    if not files:

        print("No recordings found.")
        return

    total_errors = 0
    total_warnings = 0

    for file_path in files:

        inspect_recording(
            file_path,
            metadata_index,
            dictionary_index
        )

    dictionary_errors = validate_dictionary_references(
        metadata_index,
        dictionary_index
    )

    print("\n" + "=" * 65)

    print("DATA INSPECTION COMPLETE")

    print("=" * 65)

    if dictionary_errors:

        print(
            f"Dictionary reverse-reference errors: "
            f"{len(dictionary_errors)}"
        )

    print(
        "Note: Technical validation does not establish "
        "linguistic correctness of NSL signs."
    )


if __name__ == "__main__":
    main()
