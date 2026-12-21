
import cv2
import mediapipe as mp
import time

from pathlib import Path
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent

MODEL_PATH = (
    PROJECT_DIR
    / "models"
    / "mediapipe"
    / "hand_landmarker.task"
)

CAMERA_INDEX = 2
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

MIN_HAND_DETECTION_CONFIDENCE = 0.5
MIN_HAND_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

NUM_HANDS = 2


# ==========================================
# HAND CONNECTIONS
# ==========================================

HAND_CONNECTIONS = [
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),

    # Index finger
    (0, 5), (5, 6), (6, 7), (7, 8),

    # Middle finger
    (0, 9), (9, 10), (10, 11), (11, 12),

    # Ring finger
    (0, 13), (13, 14), (14, 15), (15, 16),

    # Pinky
    (0, 17), (17, 18), (18, 19), (19, 20),

    # Palm connections
    (5, 9), (9, 13), (13, 17), (17, 5)
]


# ==========================================
# DRAWING FUNCTION
# ==========================================

def draw_hand_landmarks(frame, landmarks, label, score):

    height, width = frame.shape[:2]

    if label == "Right":
        color = (0, 255, 0)
    elif label == "Left":
        color = (255, 150, 0)
    else:
        color = (0, 255, 255)

    points = []

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)

        x = max(0, min(width - 1, x))
        y = max(0, min(height - 1, y))

        points.append((x, y))

    # Draw connections
    for start_idx, end_idx in HAND_CONNECTIONS:

        start_point = points[start_idx]
        end_point = points[end_idx]

        cv2.line(
            frame,
            start_point,
            end_point,
            color,
            2,
            cv2.LINE_AA
        )

    # Draw landmark points and IDs
    for index, point in enumerate(points):

        cv2.circle(
            frame,
            point,
            5,
            (255, 255, 255),
            -1
        )

        cv2.circle(
            frame,
            point,
            3,
            color,
            -1
        )

        cv2.putText(
            frame,
            str(index),
            (point[0] + 5, point[1] - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

    # Label near wrist
    wrist_x, wrist_y = points[0]

    cv2.putText(
        frame,
        f"{label} ({score:.2f})",
        (wrist_x - 10, wrist_y + 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        color,
        2,
        cv2.LINE_AA
    )


# ==========================================
# MAIN
# ==========================================

def main():

    print("\n================================")
    print(" NSL HAND LANDMARK VALIDATION")
    print("================================\n")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Hand model not found: {MODEL_PATH}"
        )

    print(f"Hand model: {MODEL_PATH}")
    print(f"Camera index: {CAMERA_INDEX}")

    # Initialize MediaPipe
    base_options = python.BaseOptions(
        model_asset_path=str(MODEL_PATH)
    )

    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_hands=NUM_HANDS,
        min_hand_detection_confidence=MIN_HAND_DETECTION_CONFIDENCE,
        min_hand_presence_confidence=MIN_HAND_PRESENCE_CONFIDENCE,
        min_tracking_confidence=MIN_TRACKING_CONFIDENCE
    )

    # Open camera
    camera = cv2.VideoCapture(
        CAMERA_INDEX,
        cv2.CAP_MSMF
    )

    if not camera.isOpened():
        raise RuntimeError(
            f"Could not open camera index {CAMERA_INDEX}"
        )

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    actual_width = int(
        camera.get(cv2.CAP_PROP_FRAME_WIDTH)
    )

    actual_height = int(
        camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
    )

    print(f"Camera resolution: {actual_width}x{actual_height}")

    previous_timestamp = 0

    fps_start = time.perf_counter()
    fps_counter = 0
    displayed_fps = 0.0

    try:

        with vision.HandLandmarker.create_from_options(options) as detector:

            print("\nCamera ready.")
            print("Show your hands to inspect the landmarks.")
            print("Press Q to quit.\n")

            while True:

                success, frame = camera.read()

                if not success:
                    print("Could not read camera frame.")
                    break

                # Do not flip the input image.
                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                # Strictly increasing VIDEO timestamps
                timestamp_ms = max(
                    previous_timestamp + 1,
                    int(time.monotonic() * 1000)
                )

                previous_timestamp = timestamp_ms

                result = detector.detect_for_video(
                    mp_image,
                    timestamp_ms
                )

                detected_count = len(result.hand_landmarks)

                # Draw each detected hand
                for hand_index, landmarks in enumerate(
                    result.hand_landmarks
                ):

                    label = "Unknown"
                    score = 0.0

                    if (
                        result.handedness
                        and hand_index < len(result.handedness)
                        and result.handedness[hand_index]
                    ):

                        category = result.handedness[hand_index][0]

                        label = category.category_name
                        score = category.score

                    draw_hand_landmarks(
                        frame,
                        landmarks,
                        label,
                        score
                    )

                # FPS calculation
                fps_counter += 1

                elapsed = time.perf_counter() - fps_start

                if elapsed >= 1.0:

                    displayed_fps = fps_counter / elapsed

                    fps_counter = 0
                    fps_start = time.perf_counter()

                # Display information
                cv2.rectangle(
                    frame,
                    (0, 0),
                    (frame.shape[1], 75),
                    (20, 20, 20),
                    -1
                )

                cv2.putText(
                    frame,
                    "NSL HAND LANDMARK VALIDATION",
                    (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2
                )

                cv2.putText(
                    frame,
                    f"Hands detected: {detected_count}/2",
                    (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.putText(
                    frame,
                    f"FPS: {displayed_fps:.1f}",
                    (230, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.putText(
                    frame,
                    "Q: Quit",
                    (430, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.imshow(
                    "NSL Hand Landmark Validation",
                    frame
                )

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    break

    finally:

        camera.release()
        cv2.destroyAllWindows()

        print("\nHand landmark validation closed.")


if __name__ == "__main__":
    main()

import cv2
import mediapipe as mp
import time

from pathlib import Path
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent

MODEL_PATH = (
    PROJECT_DIR
    / "models"
    / "mediapipe"
    / "hand_landmarker.task"
)

CAMERA_INDEX = 2
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

MIN_HAND_DETECTION_CONFIDENCE = 0.5
MIN_HAND_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

NUM_HANDS = 2


# ==========================================
# HAND CONNECTIONS
# ==========================================

HAND_CONNECTIONS = [
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),

    # Index finger
    (0, 5), (5, 6), (6, 7), (7, 8),

    # Middle finger
    (0, 9), (9, 10), (10, 11), (11, 12),

    # Ring finger
    (0, 13), (13, 14), (14, 15), (15, 16),

    # Pinky
    (0, 17), (17, 18), (18, 19), (19, 20),

    # Palm connections
    (5, 9), (9, 13), (13, 17), (17, 5)
]


# ==========================================
# DRAWING FUNCTION
# ==========================================

def draw_hand_landmarks(frame, landmarks, label, score):

    height, width = frame.shape[:2]

    if label == "Right":
        color = (0, 255, 0)
    elif label == "Left":
        color = (255, 150, 0)
    else:
        color = (0, 255, 255)

    points = []

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)

        x = max(0, min(width - 1, x))
        y = max(0, min(height - 1, y))

        points.append((x, y))

    # Draw connections
    for start_idx, end_idx in HAND_CONNECTIONS:

        start_point = points[start_idx]
        end_point = points[end_idx]

        cv2.line(
            frame,
            start_point,
            end_point,
            color,
            2,
            cv2.LINE_AA
        )

    # Draw landmark points and IDs
    for index, point in enumerate(points):

        cv2.circle(
            frame,
            point,
            5,
            (255, 255, 255),
            -1
        )

        cv2.circle(
            frame,
            point,
            3,
            color,
            -1
        )

        cv2.putText(
            frame,
            str(index),
            (point[0] + 5, point[1] - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

    # Label near wrist
    wrist_x, wrist_y = points[0]

    cv2.putText(
        frame,
        f"{label} ({score:.2f})",
        (wrist_x - 10, wrist_y + 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        color,
        2,
        cv2.LINE_AA
    )


# ==========================================
# MAIN
# ==========================================

def main():

    print("\n================================")
    print(" NSL HAND LANDMARK VALIDATION")
    print("================================\n")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Hand model not found: {MODEL_PATH}"
        )

    print(f"Hand model: {MODEL_PATH}")
    print(f"Camera index: {CAMERA_INDEX}")

    # Initialize MediaPipe
    base_options = python.BaseOptions(
        model_asset_path=str(MODEL_PATH)
    )

    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_hands=NUM_HANDS,
        min_hand_detection_confidence=MIN_HAND_DETECTION_CONFIDENCE,
        min_hand_presence_confidence=MIN_HAND_PRESENCE_CONFIDENCE,
        min_tracking_confidence=MIN_TRACKING_CONFIDENCE
    )

    # Open camera
    camera = cv2.VideoCapture(
        CAMERA_INDEX,
        cv2.CAP_MSMF
    )

    if not camera.isOpened():
        raise RuntimeError(
            f"Could not open camera index {CAMERA_INDEX}"
        )

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    actual_width = int(
        camera.get(cv2.CAP_PROP_FRAME_WIDTH)
    )

    actual_height = int(
        camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
    )

    print(f"Camera resolution: {actual_width}x{actual_height}")

    previous_timestamp = 0

    fps_start = time.perf_counter()
    fps_counter = 0
    displayed_fps = 0.0

    try:

        with vision.HandLandmarker.create_from_options(options) as detector:

            print("\nCamera ready.")
            print("Show your hands to inspect the landmarks.")
            print("Press Q to quit.\n")

            while True:

                success, frame = camera.read()

                if not success:
                    print("Could not read camera frame.")
                    break

                # Do not flip the input image.
                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                # Strictly increasing VIDEO timestamps
                timestamp_ms = max(
                    previous_timestamp + 1,
                    int(time.monotonic() * 1000)
                )

                previous_timestamp = timestamp_ms

                result = detector.detect_for_video(
                    mp_image,
                    timestamp_ms
                )

                detected_count = len(result.hand_landmarks)

                # Draw each detected hand
                for hand_index, landmarks in enumerate(
                    result.hand_landmarks
                ):

                    label = "Unknown"
                    score = 0.0

                    if (
                        result.handedness
                        and hand_index < len(result.handedness)
                        and result.handedness[hand_index]
                    ):

                        category = result.handedness[hand_index][0]

                        label = category.category_name
                        score = category.score

                    draw_hand_landmarks(
                        frame,
                        landmarks,
                        label,
                        score
                    )

                # FPS calculation
                fps_counter += 1

                elapsed = time.perf_counter() - fps_start

                if elapsed >= 1.0:

                    displayed_fps = fps_counter / elapsed

                    fps_counter = 0
                    fps_start = time.perf_counter()

                # Display information
                cv2.rectangle(
                    frame,
                    (0, 0),
                    (frame.shape[1], 75),
                    (20, 20, 20),
                    -1
                )

                cv2.putText(
                    frame,
                    "NSL HAND LANDMARK VALIDATION",
                    (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2
                )

                cv2.putText(
                    frame,
                    f"Hands detected: {detected_count}/2",
                    (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.putText(
                    frame,
                    f"FPS: {displayed_fps:.1f}",
                    (230, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.putText(
                    frame,
                    "Q: Quit",
                    (430, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

                cv2.imshow(
                    "NSL Hand Landmark Validation",
                    frame
                )

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    break

    finally:

        camera.release()
        cv2.destroyAllWindows()

        print("\nHand landmark validation closed.")


if __name__ == "__main__":
    main()
