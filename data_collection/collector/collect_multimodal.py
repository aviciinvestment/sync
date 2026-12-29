
import cv2
import numpy as np
import mediapipe as mp
import re
import time
import json

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_DIR = PROJECT_ROOT / "models" / "mediapipe"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"
METADATA_DIR = PROJECT_ROOT / "data" / "metadata"

RECORDINGS_FILE = METADATA_DIR / "recordings.jsonl"

CAMERA_INDEX = 2
CAMERA_BACKEND = cv2.CAP_MSMF

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

RECORD_SECONDS = 5
MAX_HANDS = 2

INPUT_FRAME_MIRRORED = False

WINDOW_NAME = "NSL STRUCTURED DATA COLLECTOR"

HAND_MODEL = MODEL_DIR / "hand_landmarker.task"
FACE_MODEL = MODEL_DIR / "face_landmarker.task"
POSE_MODEL = MODEL_DIR / "pose_landmarker.task"


# ==========================================
# MODEL VALIDATION
# ==========================================

for model_path in [HAND_MODEL, FACE_MODEL, POSE_MODEL]:

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model not found: {model_path}"
        )


# ==========================================
# MEDIAPIPE CONFIGURATION
# ==========================================

BaseOptions = python.BaseOptions
RunningMode = vision.RunningMode


hand_options = vision.HandLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=str(HAND_MODEL)
    ),
    running_mode=RunningMode.VIDEO,
    num_hands=MAX_HANDS,
    min_hand_detection_confidence=0.5,
    min_hand_presence_confidence=0.5,
    min_tracking_confidence=0.5
)


face_options = vision.FaceLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=str(FACE_MODEL)
    ),
    running_mode=RunningMode.VIDEO,
    num_faces=1,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True
)


pose_options = vision.PoseLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=str(POSE_MODEL)
    ),
    running_mode=RunningMode.VIDEO,
    num_poses=1,
    min_pose_detection_confidence=0.5,
    min_pose_presence_confidence=0.5,
    min_tracking_confidence=0.5
)


# ==========================================
# LANDMARK CONNECTIONS
# ==========================================

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


POSE_CONNECTIONS = [
    (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
    (11, 23), (12, 24),
    (23, 24),
    (23, 25), (25, 27),
    (24, 26), (26, 28)
]


# ==========================================
# GENERAL HELPERS
# ==========================================

def clean_identifier(value):

    value = value.strip().upper()

    value = re.sub(
        r"[^A-Z0-9_-]",
        "_",
        value
    )

    return value


def draw_text(
    frame,
    text,
    position,
    color=(255, 255, 255),
    scale=0.55,
    thickness=2
):

    cv2.putText(
        frame,
        text,
        position,
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        color,
        thickness,
        cv2.LINE_AA
    )


def get_next_sample_number(folder):

    folder.mkdir(
        parents=True,
        exist_ok=True
    )

    numbers = []

    for file in folder.glob("sample_*.npz"):

        match = re.search(
            r"sample_(\d+)",
            file.stem
        )

        if match:
            numbers.append(int(match.group(1)))

    return max(numbers, default=0) + 1


def get_next_repetition(signer_id, label):

    if not RECORDINGS_FILE.exists():
        return 1

    repetition_numbers = []

    with open(
        RECORDINGS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        for line in file:

            try:
                record = json.loads(line)

            except json.JSONDecodeError:
                continue

            if (
                record.get("signer_id") == signer_id
                and record.get("label") == label
                and record.get("recording_status") == "accepted"
            ):

                repetition_numbers.append(
                    int(record.get("repetition", 0))
                )

    return max(repetition_numbers, default=0) + 1


def append_metadata(record):

    METADATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        RECORDINGS_FILE,
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )


# ==========================================
# HAND EXTRACTION
# ==========================================

def extract_hands(result):

    """
    Slot 0 = anatomical RIGHT hand.
    Slot 1 = anatomical LEFT hand.

    Only unique recognized MediaPipe handedness
    labels are assigned.

    Unknown or duplicate labels are rejected.
    No screen-position fallback is used.
    """

    hands = np.zeros(
        (2, 21, 3),
        dtype=np.float32
    )

    detected = [False, False]

    raw_labels = []
    candidates = []

    ambiguous = False

    assignment_method = "none"

    if not result.hand_landmarks:

        return (
            hands,
            detected,
            raw_labels,
            ambiguous,
            assignment_method
        )

    for index, hand_landmarks in enumerate(
        result.hand_landmarks
    ):

        label = "Unknown"

        if (
            result.handedness
            and index < len(result.handedness)
            and result.handedness[index]
        ):

            label = (
                result.handedness[index][0].category_name
            )

        raw_labels.append(label)

        candidates.append({
            "landmarks": hand_landmarks,
            "label": label
        })

    label_counts = Counter(raw_labels)

    assignments = []

    for candidate in candidates:

        label = candidate["label"]

        if label_counts[label] > 1:

            ambiguous = True
            continue

        if label == "Right":
            slot = 0

        elif label == "Left":
            slot = 1

        else:
            ambiguous = True
            continue

        if detected[slot]:

            ambiguous = True
            continue

        detected[slot] = True

        assignments.append(
            (candidate, slot)
        )

    if not assignments:

        assignment_method = (
            "ambiguous_labels" if ambiguous else "none"
        )

    elif ambiguous:

        assignment_method = "partial_handedness"

    else:

        assignment_method = "handedness"

    for candidate, slot in assignments:

        for index, landmark in enumerate(
            candidate["landmarks"]
        ):

            hands[slot, index] = [
                landmark.x,
                landmark.y,
                landmark.z
            ]

    return (
        hands,
        detected,
        raw_labels,
        ambiguous,
        assignment_method
    )


# ==========================================
# DRAWING FUNCTIONS
# ==========================================

def draw_hand(frame, landmarks, color=(0, 255, 0)):

    height, width = frame.shape[:2]

    points = []

    for landmark in landmarks:

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

        cv2.circle(
            frame,
            (x, y),
            3,
            color,
            -1
        )

    for start, end in HAND_CONNECTIONS:

        cv2.line(
            frame,
            points[start],
            points[end],
            color,
            2
        )


def draw_hand_label(frame, landmarks, label):

    height, width = frame.shape[:2]

    wrist = landmarks[0]

    x = int(wrist.x * width)
    y = int(wrist.y * height)

    draw_text(
        frame,
        label,
        (x, y - 12),
        (0, 255, 255),
        0.6,
        2
    )


def draw_face(frame, landmarks):

    height, width = frame.shape[:2]

    for landmark in landmarks:

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        cv2.circle(
            frame,
            (x, y),
            1,
            (255, 0, 255),
            -1
        )


def draw_pose(frame, landmarks):

    height, width = frame.shape[:2]

    points = []

    for landmark in landmarks:

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

    for start, end in POSE_CONNECTIONS:

        if (
            landmarks[start].visibility > 0.5
            and landmarks[end].visibility > 0.5
        ):

            cv2.line(
                frame,
                points[start],
                points[end],
                (255, 100, 0),
                2
            )

    for index in [
        11, 12, 13, 14, 15, 16,
        23, 24, 25, 26, 27, 28
    ]:

        if landmarks[index].visibility > 0.5:

            cv2.circle(
                frame,
                points[index],
                4,
                (255, 100, 0),
                -1
            )


# ==========================================
# SAVE SAMPLE
# ==========================================

def save_sample(
    label,
    signer_id,
    category,
    repetition,
    expected_hands,
    arrays,
    diagnostics
):

    folder = OUTPUT_DIR / label

    folder.mkdir(
        parents=True,
        exist_ok=True
    )

    sample_number = get_next_sample_number(folder)

    filename = f"sample_{sample_number:04d}.npz"

    output_path = folder / filename

    np.savez_compressed(

        output_path,

        schema_version=np.array(4),

        label=np.array(label),

        signer_id=np.array(signer_id),

        category=np.array(category),

        repetition=np.array(repetition),

        recording_type=np.array("isolated"),

        expected_hands=np.array(expected_hands),

        hands=np.array(
            arrays["hands"],
            dtype=np.float32
        ),

        face=np.array(
            arrays["face"],
            dtype=np.float32
        ),

        blendshapes=np.array(
            arrays["blendshapes"],
            dtype=np.float32
        ),

        pose=np.array(
            arrays["pose"],
            dtype=np.float32
        ),

        timestamps=np.array(
            arrays["timestamps"],
            dtype=np.int64
        ),

        raw_hand_counts=np.array(
            diagnostics["raw_hand_counts"],
            dtype=np.int32
        ),

        handedness_labels=np.array(
            diagnostics["handedness_labels"],
            dtype=str
        ),

        ambiguous_frames=np.array(
            diagnostics["ambiguous_frames"],
            dtype=bool
        ),

        assignment_methods=np.array(
            diagnostics["assignment_methods"],
            dtype=str
        ),

        right_hand_detection_rate=np.array(
            diagnostics["right_rate"]
        ),

        left_hand_detection_rate=np.array(
            diagnostics["left_rate"]
        ),

        both_detection_rate=np.array(
            diagnostics["both_rate"]
        ),

        face_detection_rate=np.array(
            diagnostics["face_rate"]
        ),

        pose_detection_rate=np.array(
            diagnostics["pose_rate"]
        ),

        recording_fps=np.array(
            diagnostics["recording_fps"]
        ),

        input_frame_mirrored=np.array(
            INPUT_FRAME_MIRRORED
        ),

        diagnostic_only=np.array(False)
    )

    return output_path


# ==========================================
# COLLECTOR INPUT
# ==========================================

def get_session_information():

    print("\n================================")
    print(" NSL STRUCTURED DATA COLLECTOR")
    print("================================\n")

    signer_id = clean_identifier(
        input("Enter signer ID (e.g. SIGNER_001): ")
    )

    if not signer_id:
        raise ValueError("Signer ID cannot be empty.")

    category = clean_identifier(
        input(
            "Enter category "
            "(e.g. GREETINGS, QUESTIONS): "
        )
    )

    if not category:
        raise ValueError("Category cannot be empty.")

    label = clean_identifier(
        input(
            "Enter approved sign label/gloss: "
        )
    )

    if not label:
        raise ValueError("Sign label cannot be empty.")

    while True:

        try:

            expected_hands = int(
                input(
                    "How many hands does this sign use (1 or 2)? "
                )
            )

            if expected_hands in [1, 2]:
                break

            print("Enter 1 or 2.")

        except ValueError:
            print("Enter a valid number.")

    repetition = get_next_repetition(
        signer_id,
        label
    )

    print("\nSESSION DETAILS")
    print("-----------------------------")
    print(f"Signer: {signer_id}")
    print(f"Category: {category}")
    print(f"Sign: {label}")
    print(f"Repetition: {repetition}")
    print(f"Expected hands: {expected_hands}")
    print("-----------------------------")

    return (
        signer_id,
        category,
        label,
        expected_hands,
        repetition
    )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    (
        signer_id,
        category,
        label,
        expected_hands,
        repetition
    ) = get_session_information()

    camera = cv2.VideoCapture(
        CAMERA_INDEX,
        CAMERA_BACKEND
    )

    camera.set(
        cv2.CAP_PROP_FRAME_WIDTH,
        FRAME_WIDTH
    )

    camera.set(
        cv2.CAP_PROP_FRAME_HEIGHT,
        FRAME_HEIGHT
    )

    camera.set(
        cv2.CAP_PROP_BUFFERSIZE,
        1
    )

    if not camera.isOpened():

        print("Could not open camera.")
        return

    print("\nCamera ready.")
    print("Position the signer in the camera view.")
    print("Press S to record.")
    print("Press Q to quit.\n")

    recording = False
    recording_start = 0

    previous_timestamp = 0

    fps_start = time.perf_counter()
    fps_count = 0
    current_fps = 0.0

    arrays = {}
    diagnostics = {}

    frames_hands = []
    frames_face = []
    frames_blendshapes = []
    frames_pose = []
    timestamps = []

    raw_hand_counts = []
    handedness_labels = []
    ambiguous_frames = []
    assignment_methods = []

    right_detected = 0
    left_detected = 0
    both_detected = 0
    face_detected = 0
    pose_detected = 0

    total_frames = 0

    review_pending = False

    try:

        with vision.HandLandmarker.create_from_options(
            hand_options
        ) as hand_detector, \
             vision.FaceLandmarker.create_from_options(
                 face_options
             ) as face_detector, \
             vision.PoseLandmarker.create_from_options(
                 pose_options
             ) as pose_detector:

            while True:

                success, frame = camera.read()

                if not success:
                    print("Camera frame could not be read.")
                    break

                display = frame.copy()

                current_time = time.monotonic()

                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                timestamp = max(
                    previous_timestamp + 1,
                    int(current_time * 1000)
                )

                previous_timestamp = timestamp

                # ----------------------------------
                # DETECTION
                # ----------------------------------

                hand_result = hand_detector.detect_for_video(
                    mp_image,
                    timestamp
                )

                (
                    hand_data,
                    hand_detected,
                    raw_labels,
                    ambiguous,
                    assignment_method
                ) = extract_hands(hand_result)

                face_result = face_detector.detect_for_video(
                    mp_image,
                    timestamp
                )

                pose_result = pose_detector.detect_for_video(
                    mp_image,
                    timestamp
                )

                face_ok = bool(face_result.face_landmarks)
                pose_ok = bool(pose_result.pose_landmarks)

                hand_count = len(
                    hand_result.hand_landmarks or []
                )

                # ----------------------------------
                # DRAW DETECTIONS
                # ----------------------------------

                if hand_result.hand_landmarks:

                    for index, landmarks in enumerate(
                        hand_result.hand_landmarks
                    ):

                        draw_hand(display, landmarks)

                        raw_label = (
                            raw_labels[index]
                            if index < len(raw_labels)
                            else "Unknown"
                        )

                        draw_hand_label(
                            display,
                            landmarks,
                            raw_label
                        )

                if face_ok:

                    draw_face(
                        display,
                        face_result.face_landmarks[0]
                    )

                if pose_ok:

                    draw_pose(
                        display,
                        pose_result.pose_landmarks[0]
                    )

                # ----------------------------------
                # FPS
                # ----------------------------------

                fps_count += 1

                elapsed_fps = (
                    time.perf_counter() - fps_start
                )

                if elapsed_fps >= 1:

                    current_fps = fps_count / elapsed_fps

                    fps_count = 0
                    fps_start = time.perf_counter()

                # ----------------------------------
                # DISPLAY
                # ----------------------------------

                if recording:

                    remaining = max(
                        0,
                        RECORD_SECONDS - (
                            current_time - recording_start
                        )
                    )

                    draw_text(
                        display,
                        f"RECORDING: {remaining:.1f}s",
                        (20, 30),
                        (0, 0, 255)
                    )

                elif review_pending:

                    draw_text(
                        display,
                        "REVIEW: Y=ACCEPT | R=REJECT",
                        (20, 30),
                        (0, 255, 255)
                    )

                else:

                    draw_text(
                        display,
                        "READY - PRESS S TO RECORD",
                        (20, 30),
                        (0, 255, 0)
                    )

                draw_text(
                    display,
                    f"Signer: {signer_id}",
                    (20, 65)
                )

                draw_text(
                    display,
                    f"Sign: {label}",
                    (20, 95)
                )

                draw_text(
                    display,
                    f"Repetition: {repetition}",
                    (20, 125)
                )

                draw_text(
                    display,
                    f"Raw hands: {hand_count}",
                    (20, 155)
                )

                draw_text(
                    display,
                    f"Right slot: {hand_detected[0]}",
                    (20, 185)
                )

                draw_text(
                    display,
                    f"Left slot: {hand_detected[1]}",
                    (20, 215)
                )

                draw_text(
                    display,
                    f"Face: {face_ok}",
                    (20, 245)
                )

                draw_text(
                    display,
                    f"Pose: {pose_ok}",
                    (20, 275)
                )

                draw_text(
                    display,
                    f"FPS: {current_fps:.1f}",
                    (20, 305),
                    (0, 255, 255)
                )

                cv2.imshow(
                    WINDOW_NAME,
                    display
                )

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    print("\nExiting collector.")
                    break

                # ----------------------------------
                # REVIEW DECISION
                # ----------------------------------

                if review_pending:

                    if key == ord("y"):

                        output_path = save_sample(
                            label,
                            signer_id,
                            category,
                            repetition,
                            expected_hands,
                            arrays,
                            diagnostics
                        )

                        recording_id = (
                            f"{signer_id}_{label}_"
                            f"{repetition:03d}"
                        )

                        metadata = {
                            "recording_id": recording_id,
                            "signer_id": signer_id,
                            "label": label,
                            "category": category,
                            "repetition": repetition,
                            "recording_type": "isolated",
                            "file_path": str(
                                output_path.relative_to(
                                    PROJECT_ROOT / "data"
                                )
                            ).replace("\\", "/"),
                            "recording_status": "accepted",
                            "quality_status": "pending_review",
                            "reviewer_id": None,
                            "frames": total_frames,
                            "recording_fps": diagnostics[
                                "recording_fps"
                            ],
                            "right_detection_rate": diagnostics[
                                "right_rate"
                            ],
                            "left_detection_rate": diagnostics[
                                "left_rate"
                            ],
                            "both_detection_rate": diagnostics[
                                "both_rate"
                            ],
                            "face_detection_rate": diagnostics[
                                "face_rate"
                            ],
                            "pose_detection_rate": diagnostics[
                                "pose_rate"
                            ],
                            "ambiguous_frame_rate": (
                                sum(ambiguous_frames) / total_frames
                            ),
                            "recorded_at": datetime.now(
                                timezone.utc
                            ).isoformat()
                        }

                        append_metadata(metadata)

                        print("\nRecording accepted.")
                        print(f"Saved: {output_path}")

                        repetition += 1
                        review_pending = False

                        print(
                            f"\nNext repetition: {repetition}"
                        )

                    elif key == ord("r"):

                        print(
                            "\nRecording rejected. "
                            "No file was saved."
                        )

                        review_pending = False

                    continue

                # ----------------------------------
                # START RECORDING
                # ----------------------------------

                if key == ord("s") and not recording:

                    recording = True
                    recording_start = time.monotonic()

                    frames_hands = []
                    frames_face = []
                    frames_blendshapes = []
                    frames_pose = []
                    timestamps = []

                    raw_hand_counts = []
                    handedness_labels = []
                    ambiguous_frames = []
                    assignment_methods = []

                    right_detected = 0
                    left_detected = 0
                    both_detected = 0
                    face_detected = 0
                    pose_detected = 0

                    total_frames = 0

                    print("\nRecording started...")

                    continue

                # ----------------------------------
                # COLLECT DATA
                # ----------------------------------

                if recording:

                    elapsed = (
                        time.monotonic() - recording_start
                    )

                    if elapsed <= RECORD_SECONDS:

                        total_frames += 1

                        frames_hands.append(hand_data)

                        # FACE
                        if face_ok:

                            face_landmarks = (
                                face_result.face_landmarks[0]
                            )

                            face_array = np.array(
                                [
                                    [lm.x, lm.y, lm.z]
                                    for lm in face_landmarks
                                ],
                                dtype=np.float32
                            )

                            face_detected += 1

                        else:

                            face_array = np.zeros(
                                (478, 3),
                                dtype=np.float32
                            )

                        frames_face.append(face_array)

                        # BLENDSHAPES
                        if (
                            face_ok
                            and face_result.face_blendshapes
                        ):

                            categories = (
                                face_result.face_blendshapes[0]
                            )

                            blendshape_array = np.array(
                                [
                                    category.score
                                    for category in categories
                                ],
                                dtype=np.float32
                            )

                            if len(blendshape_array) != 52:

                                blendshape_array = np.zeros(
                                    52,
                                    dtype=np.float32
                                )

                        else:

                            blendshape_array = np.zeros(
                                52,
                                dtype=np.float32
                            )

                        frames_blendshapes.append(
                            blendshape_array
                        )

                        # POSE
                        if pose_ok:

                            pose_landmarks = (
                                pose_result.pose_landmarks[0]
                            )

                            pose_array = np.array(
                                [
                                    [
                                        lm.x,
                                        lm.y,
                                        lm.z,
                                        lm.visibility
                                    ]
                                    for lm in pose_landmarks
                                ],
                                dtype=np.float32
                            )

                            pose_detected += 1

                        else:

                            pose_array = np.zeros(
                                (33, 4),
                                dtype=np.float32
                            )

                        frames_pose.append(pose_array)

                        timestamps.append(timestamp)

                        raw_hand_counts.append(hand_count)

                        handedness_labels.append(
                            "|".join(raw_labels)
                        )

                        ambiguous_frames.append(ambiguous)

                        assignment_methods.append(
                            assignment_method
                        )

                        if hand_detected[0]:
                            right_detected += 1

                        if hand_detected[1]:
                            left_detected += 1

                        if all(hand_detected):
                            both_detected += 1

                    else:

                        recording = False

                        if total_frames == 0:
                            print("No frames captured.")
                            continue

                        duration = (
                            timestamps[-1] - timestamps[0]
                        ) / 1000.0

                        recording_fps = (
                            (total_frames - 1) / duration
                            if duration > 0
                            else 0.0
                        )

                        right_rate = right_detected / total_frames
                        left_rate = left_detected / total_frames
                        both_rate = both_detected / total_frames
                        face_rate = face_detected / total_frames
                        pose_rate = pose_detected / total_frames

                        diagnostics = {
                            "raw_hand_counts": raw_hand_counts,
                            "handedness_labels": handedness_labels,
                            "ambiguous_frames": ambiguous_frames,
                            "assignment_methods": assignment_methods,
                            "right_rate": right_rate,
                            "left_rate": left_rate,
                            "both_rate": both_rate,
                            "face_rate": face_rate,
                            "pose_rate": pose_rate,
                            "recording_fps": recording_fps
                        }

                        arrays = {
                            "hands": frames_hands,
                            "face": frames_face,
                            "blendshapes": frames_blendshapes,
                            "pose": frames_pose,
                            "timestamps": timestamps
                        }

                        print("\n========== RECORDING REVIEW ==========")
                        print(f"Frames: {total_frames}")
                        print(f"Duration: {duration:.2f}s")
                        print(f"FPS: {recording_fps:.2f}")

                        print(
                            f"Right coverage: {right_rate * 100:.1f}%"
                        )

                        print(
                            f"Left coverage: {left_rate * 100:.1f}%"
                        )

                        print(
                            f"Both hands: {both_rate * 100:.1f}%"
                        )

                        print(
                            f"Face coverage: {face_rate * 100:.1f}%"
                        )

                        print(
                            f"Pose coverage: {pose_rate * 100:.1f}%"
                        )

                        print(
                            f"Ambiguous frames: "
                            f"{sum(ambiguous_frames)}"
                        )

                        print("\nPress Y to accept this recording.")
                        print("Press R to reject and repeat.")

                        review_pending = True

    finally:

        camera.release()
        cv2.destroyAllWindows()

        print("\nCamera released.")


if __name__ == "__main__":
    main()
