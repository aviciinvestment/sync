
import cv2
import time
import mediapipe as mp

from pathlib import Path
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent

MODEL_PATH = PROJECT_DIR / "models" / "mediapipe" / "pose_landmarker.task"

CAMERA_INDEX = 2
CAMERA_BACKEND = cv2.CAP_MSMF

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

MIN_POSE_DETECTION_CONFIDENCE = 0.5
MIN_POSE_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

VISIBILITY_THRESHOLD = 0.5

WINDOW_NAME = "NSL POSE LANDMARK VALIDATION"


# ==========================================
# VALIDATE MODEL
# ==========================================

if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"Pose model not found: {MODEL_PATH}"
    )


# ==========================================
# POSE CONNECTIONS
# MediaPipe Pose landmark indices
# ==========================================

POSE_CONNECTIONS = [
    # Face
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),

    # Shoulders and upper body
    (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
    (11, 23), (12, 24),
    (23, 24),

    # Left arm
    (15, 17), (15, 19), (15, 21),
    (17, 19),

    # Right arm
    (16, 18), (16, 20), (16, 22),
    (18, 20),

    # Torso and legs
    (23, 25), (25, 27),
    (24, 26), (26, 28),
    (27, 29), (29, 31),
    (28, 30), (30, 32),
    (27, 31), (28, 32)
]


# ==========================================
# INITIALIZE CAMERA
# ==========================================

cap = cv2.VideoCapture(CAMERA_INDEX, CAMERA_BACKEND)

if not cap.isOpened():
    raise RuntimeError(
        f"Could not open camera index {CAMERA_INDEX}"
    )

cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

print("=" * 45)
print("NSL POSE LANDMARK VALIDATION")
print("=" * 45)
print(f"Camera: {CAMERA_INDEX}")
print(f"Resolution: {actual_width}x{actual_height}")
print(f"Model: {MODEL_PATH.name}")
print()
print("Press Q to quit.")
print("=" * 45)


# ==========================================
# INITIALIZE MEDIAPIPE POSE LANDMARKER
# ==========================================

base_options = python.BaseOptions(
    model_asset_path=str(MODEL_PATH)
)

options = vision.PoseLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_poses=1,
    min_pose_detection_confidence=MIN_POSE_DETECTION_CONFIDENCE,
    min_pose_presence_confidence=MIN_POSE_PRESENCE_CONFIDENCE,
    min_tracking_confidence=MIN_TRACKING_CONFIDENCE,
    output_segmentation_masks=False
)

detector = vision.PoseLandmarker.create_from_options(options)


# ==========================================
# DRAWING FUNCTIONS
# ==========================================

def draw_text(
    image,
    text,
    position,
    color=(255, 255, 255),
    scale=0.5,
    thickness=1
):
    cv2.putText(
        image,
        text,
        position,
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        color,
        thickness,
        cv2.LINE_AA
    )


def draw_pose(image, landmarks):

    height, width = image.shape[:2]

    points = []

    for landmark in landmarks:

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

    # Draw connections first.
    for start_idx, end_idx in POSE_CONNECTIONS:

        start = landmarks[start_idx]
        end = landmarks[end_idx]

        if (
            start.visibility >= VISIBILITY_THRESHOLD
            and end.visibility >= VISIBILITY_THRESHOLD
        ):

            cv2.line(
                image,
                points[start_idx],
                points[end_idx],
                (255, 180, 0),
                2
            )

    # Draw landmarks.
    for index, landmark in enumerate(landmarks):

        x, y = points[index]

        if (
            landmark.visibility >= VISIBILITY_THRESHOLD
            and 0 <= x < width
            and 0 <= y < height
        ):

            cv2.circle(
                image,
                (x, y),
                4,
                (0, 255, 180),
                -1
            )


def draw_visibility_panel(image, landmarks):

    panel_x = 10
    panel_y = 120

    panel_width = 230
    panel_height = 195

    overlay = image.copy()

    cv2.rectangle(
        overlay,
        (panel_x, panel_y),
        (panel_x + panel_width, panel_y + panel_height),
        (20, 20, 20),
        -1
    )

    cv2.addWeighted(
        overlay,
        0.70,
        image,
        0.30,
        0,
        image
    )

    draw_text(
        image,
        "BODY LANDMARK VISIBILITY",
        (panel_x + 10, panel_y + 22),
        (0, 255, 180),
        0.45
    )

    important_landmarks = {
        0: "Nose",
        11: "Left shoulder",
        12: "Right shoulder",
        13: "Left elbow",
        14: "Right elbow",
        15: "Left wrist",
        16: "Right wrist",
        23: "Left hip",
        24: "Right hip"
    }

    for row, (index, name) in enumerate(
        important_landmarks.items()
    ):

        visibility = landmarks[index].visibility

        color = (
            (0, 255, 0)
            if visibility >= VISIBILITY_THRESHOLD
            else (0, 0, 255)
        )

        draw_text(
            image,
            f"{name}: {visibility:.2f}",
            (panel_x + 10, panel_y + 48 + row * 16),
            color,
            0.39
        )


# ==========================================
# MAIN LOOP
# ==========================================

previous_timestamp = 0
previous_time = time.time()

fps = 0.0

try:

    while cap.isOpened():

        success, frame = cap.read()

        if not success:
            print("Camera frame could not be read.")
            break

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        timestamp_ms = max(
            previous_timestamp + 1,
            int(time.monotonic() * 1000)
        )

        previous_timestamp = timestamp_ms

        result = detector.detect_for_video(
            mp_image,
            timestamp_ms
        )

        pose_detected = bool(result.pose_landmarks)

        if pose_detected:

            landmarks = result.pose_landmarks[0]

            draw_pose(
                frame,
                landmarks
            )

            visible_count = sum(
                landmark.visibility >= VISIBILITY_THRESHOLD
                for landmark in landmarks
            )

            draw_visibility_panel(
                frame,
                landmarks
            )

            draw_text(
                frame,
                "POSE DETECTED",
                (10, 30),
                (0, 255, 0),
                0.6,
                2
            )

            draw_text(
                frame,
                f"Landmarks: {len(landmarks)}",
                (10, 55),
                (0, 255, 0)
            )

            draw_text(
                frame,
                f"Visible landmarks: {visible_count}/33",
                (10, 80),
                (0, 255, 0)
            )

        else:

            draw_text(
                frame,
                "NO POSE DETECTED",
                (10, 30),
                (0, 0, 255),
                0.7,
                2
            )

            draw_text(
                frame,
                "Move back so your upper body is visible.",
                (10, 60)
            )

        # FPS calculation.
        current_time = time.time()

        elapsed = current_time - previous_time

        if elapsed > 0:

            instant_fps = 1.0 / elapsed

            fps = (
                0.9 * fps + 0.1 * instant_fps
                if fps > 0
                else instant_fps
            )

        previous_time = current_time

        draw_text(
            frame,
            f"FPS: {fps:.1f}",
            (FRAME_WIDTH - 120, 30),
            (255, 255, 0),
            0.55
        )

        # Movement tests.
        instructions = [
            "TEST BODY MOVEMENT:",
            "1. Raise both arms",
            "2. Raise left arm",
            "3. Raise right arm",
            "4. Move shoulders",
            "5. Lean left/right",
            "6. Lean forward/back"
        ]

        instruction_x = FRAME_WIDTH - 205
        instruction_y = 110

        for index, instruction in enumerate(instructions):

            draw_text(
                frame,
                instruction,
                (
                    instruction_x,
                    instruction_y + index * 22
                ),
                (255, 255, 255),
                0.40
            )

        draw_text(
            frame,
            "Press Q to quit",
            (10, FRAME_HEIGHT - 15),
            (255, 255, 255),
            0.45
        )

        cv2.imshow(
            WINDOW_NAME,
            frame
        )

        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break

finally:

    cap.release()
    detector.close()
    cv2.destroyAllWindows()

    print("\nPose validation closed.")
