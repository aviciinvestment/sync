
import cv2
import mediapipe as mp
import numpy as np
import time
import re

from pathlib import Path
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = BASE_DIR / "models" / "mediapipe" / "hand_landmarker.task"
DATA_DIR = BASE_DIR / "data" / "raw"

CAMERA_INDEX = 2
RECORDING_DURATION = 4
MAX_HANDS = 2

MIN_DETECTION_RATE = 0.80

# Hand slots:
# 0 = Anatomical left hand
# 1 = Anatomical right hand


# ==========================================
# INITIALIZE MEDIAPIPE
# ==========================================

base_options = python.BaseOptions(
    model_asset_path=str(MODEL_PATH)
)

options = vision.HandLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_hands=MAX_HANDS
)

landmarker = vision.HandLandmarker.create_from_options(options)


# ==========================================
# OPEN CAMERA
# ==========================================

cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cap.isOpened():
    landmarker.close()
    raise RuntimeError("Could not open webcam index 2.")

print("\nCamera initialized successfully.")


# ==========================================
# DRAW LANDMARKS
# ==========================================

def draw_hand(frame, landmarks, connections, hand_name):

    height, width = frame.shape[:2]

    points = []

    for landmark in landmarks:

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

        cv2.circle(
            frame,
            (x, y),
            5,
            (0, 255, 0),
            -1
        )

    for connection in connections:

        start = points[connection.start]
        end = points[connection.end]

        cv2.line(
            frame,
            start,
            end,
            (255, 0, 0),
            2
        )

    wrist_x, wrist_y = points[0]

    cv2.putText(
        frame,
        hand_name,
        (wrist_x, wrist_y - 15),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2
    )


# ==========================================
# EXTRACT BOTH HANDS
# ==========================================

def extract_hands(result):

    # Fixed structure:
    # 0 = left hand
    # 1 = right hand

    hands = np.zeros(
        (2, 21, 3),
        dtype=np.float32
    )

    detected = [False, False]

    for index, hand_landmarks in enumerate(
        result.hand_landmarks
    ):

        if index >= len(result.handedness):
            continue

        classification = result.handedness[index]

        if not classification:
            continue

        label = classification[0].category_name

        # MediaPipe handedness assumes mirrored input.
        # Our camera input is not mirrored, so swap labels.

        if label == "Left":
            slot = 1
        elif label == "Right":
            slot = 0
        else:
            continue

        coordinates = np.array(
            [
                [point.x, point.y, point.z]
                for point in hand_landmarks
            ],
            dtype=np.float32
        )

        hands[slot] = coordinates
        detected[slot] = True

    return hands, detected


# ==========================================
# RECORD ONE SEQUENCE
# ==========================================

def record_sequence(label, sample_number, expected_hands):

    print(f"\nPreparing sample {sample_number} for {label}.")

    frames = []

    frames_with_required_hands = 0
    left_detected_frames = 0
    right_detected_frames = 0

    start_time = None
    recording = False

    previous_timestamp = 0

    while True:

        ret, frame = cap.read()

        if not ret:
            print("Camera frame could not be read.")
            return False

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb
        )

        timestamp = max(
            previous_timestamp + 1,
            int(time.monotonic() * 1000)
        )

        previous_timestamp = timestamp

        result = landmarker.detect_for_video(
            mp_image,
            timestamp
        )

        current_hands, detected = extract_hands(result)

        # Draw detected hands

        for index, hand_landmarks in enumerate(
            result.hand_landmarks
        ):

            hand_label = result.handedness[index][0].category_name

            # Convert MediaPipe label to anatomical label
            anatomical_label = (
                "Right Hand" if hand_label == "Left"
                else "Left Hand"
            )

            draw_hand(
                frame,
                hand_landmarks,
                mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS,
                anatomical_label
            )

        # ==================================
        # RECORDING
        # ==================================

        if recording:

            frames.append(current_hands)

            if detected[0]:
                left_detected_frames += 1

            if detected[1]:
                right_detected_frames += 1

            hands_detected = sum(detected)

            if hands_detected >= expected_hands:
                frames_with_required_hands += 1

            elapsed = time.monotonic() - start_time

            remaining = max(
                0,
                RECORDING_DURATION - elapsed
            )

            cv2.putText(
                frame,
                f"RECORDING: {remaining:.1f}s",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2
            )

            if elapsed >= RECORDING_DURATION:

                sequence = np.array(
                    frames,
                    dtype=np.float32
                )

                detection_rate = (
                    frames_with_required_hands / len(frames)
                )

                left_rate = left_detected_frames / len(frames)
                right_rate = right_detected_frames / len(frames)

                print("\nRecording analysis")
                print("------------------")

                print(f"Frames: {len(sequence)}")

                print(
                    f"Left hand coverage: {left_rate * 100:.1f}%"
                )

                print(
                    f"Right hand coverage: {right_rate * 100:.1f}%"
                )

                print(
                    f"Required hand coverage: "
                    f"{detection_rate * 100:.1f}%"
                )

                # Reject poor recordings

                if detection_rate < MIN_DETECTION_RATE:

                    print("\nSAMPLE REJECTED.")

                    print(
                        "Insufficient hand detection. "
                        "Please try again."
                    )

                    return True

                # Save recording

                label_dir = DATA_DIR / label

                label_dir.mkdir(
                    parents=True,
                    exist_ok=True
                )

                filename = (
                    f"sample_{sample_number:04d}.npz"
                )

                output_path = label_dir / filename

                np.savez_compressed(
                    output_path,
                    landmarks=sequence,
                    label=label,
                    detected_frames=frames_with_required_hands,
                    detection_rate=detection_rate,
                    left_detection_rate=left_rate,
                    right_detection_rate=right_rate,
                    expected_hands=expected_hands,
                    duration=RECORDING_DURATION
                )

                print("\nSAMPLE SAVED!")
                print(f"Location: {output_path}")
                print(f"Shape: {sequence.shape}")

                return True

        # ==================================
        # IDLE DISPLAY
        # ==================================

        else:

            cv2.putText(
                frame,
                f"Sign: {label}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Expected hands: {expected_hands}",
                (20, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                "Press S to record | Q to quit",
                (20, 110),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

        cv2.imshow(
            "NSL Two-Hand Dataset Collector",
            frame
        )

        key = cv2.waitKey(1) & 0xFF

        if key == ord("s") and not recording:

            frames = []

            frames_with_required_hands = 0
            left_detected_frames = 0
            right_detected_frames = 0

            start_time = time.monotonic()
            recording = True

            print("\nRecording started...")

        elif key == ord("q"):

            return False


# ==========================================
# MAIN PROGRAM
# ==========================================

try:

    label = input(
        "\nEnter sign label (e.g. TEST_SIGN): "
    ).strip().upper()

    label = re.sub(
        r"[^A-Z0-9_-]",
        "_",
        label
    )

    if not label:
        raise ValueError("A valid label is required.")

    expected_hands = int(
        input(
            "\nHow many hands does this sign require? (1 or 2): "
        )
    )

    if expected_hands not in (1, 2):
        raise ValueError("Enter either 1 or 2.")

    label_dir = DATA_DIR / label

    label_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    existing = list(
        label_dir.glob("sample_*.npz")
    )

    sample_number = max(
        [
            int(file.stem.split("_")[1])
            for file in existing
        ],
        default=0
    ) + 1

    print("\nNSL TWO-HAND DATASET COLLECTOR")
    print("-----------------------------")

    print(f"Sign: {label}")
    print(f"Expected hands: {expected_hands}")
    print(f"Camera: {CAMERA_INDEX}")
    print(f"Duration: {RECORDING_DURATION} seconds")

    print(
        f"Minimum detection: "
        f"{MIN_DETECTION_RATE * 100:.0f}%"
    )

    print("\nPress S to record.")
    print("Press Q to quit.")

    while True:

        success = record_sequence(
            label,
            sample_number,
            expected_hands
        )

        if not success:
            break

        sample_number += 1

finally:

    cap.release()
    landmarker.close()
    cv2.destroyAllWindows()

    print("\nDataset collection stopped.")
