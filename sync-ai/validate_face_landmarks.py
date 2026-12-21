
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

MODEL_PATH = PROJECT_DIR / "models" / "mediapipe" / "face_landmarker.task"

CAMERA_INDEX = 2
CAMERA_BACKEND = cv2.CAP_MSMF

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

MIN_FACE_DETECTION_CONFIDENCE = 0.5
MIN_FACE_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

WINDOW_NAME = "NSL FACE LANDMARK VALIDATION"


# ==========================================
# VALIDATE MODEL
# ==========================================

if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"Face model not found: {MODEL_PATH}"
    )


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
print("NSL FACE LANDMARK VALIDATION")
print("=" * 45)
print(f"Camera: {CAMERA_INDEX}")
print(f"Resolution: {actual_width}x{actual_height}")
print(f"Model: {MODEL_PATH.name}")
print()
print("Press Q to quit.")
print("=" * 45)


# ==========================================
# INITIALIZE MEDIAPIPE FACE LANDMARKER
# ==========================================

base_options = python.BaseOptions(
    model_asset_path=str(MODEL_PATH)
)

options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    min_face_detection_confidence=MIN_FACE_DETECTION_CONFIDENCE,
    min_face_presence_confidence=MIN_FACE_PRESENCE_CONFIDENCE,
    min_tracking_confidence=MIN_TRACKING_CONFIDENCE,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True
)

detector = vision.FaceLandmarker.create_from_options(options)


# ==========================================
# DISPLAY HELPERS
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


def draw_face_landmarks(image, landmarks):
    height, width = image.shape[:2]

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)

        if 0 <= x < width and 0 <= y < height:
            cv2.circle(
                image,
                (x, y),
                1,
                (0, 255, 180),
                -1
            )


def draw_blendshape_panel(image, blendshapes):
    panel_x = 10
    panel_y = 125

    panel_width = 260
    panel_height = 205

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
        "TOP FACIAL BLENDSHAPES",
        (panel_x + 10, panel_y + 22),
        (0, 255, 180),
        0.48,
        1
    )

    if not blendshapes:
        draw_text(
            image,
            "No blendshape data",
            (panel_x + 10, panel_y + 55),
            (0, 0, 255)
        )
        return

    sorted_shapes = sorted(
        blendshapes,
        key=lambda item: item.score,
        reverse=True
    )

    for index, category in enumerate(sorted_shapes[:8]):
        name = category.category_name
        score = category.score

        y = panel_y + 48 + index * 19

        draw_text(
            image,
            f"{name}: {score:.3f}",
            (panel_x + 10, y),
            (255, 255, 255),
            0.42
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

        # Keep the original camera frame orientation.
        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        # MediaPipe VIDEO timestamps must increase.
        timestamp_ms = max(
            previous_timestamp + 1,
            int(time.monotonic() * 1000)
        )

        previous_timestamp = timestamp_ms

        result = detector.detect_for_video(
            mp_image,
            timestamp_ms
        )

        face_detected = bool(result.face_landmarks)

        if face_detected:

            landmarks = result.face_landmarks[0]

            # Draw all 478 landmarks.
            draw_face_landmarks(
                frame,
                landmarks
            )

            blendshapes = []

            if result.face_blendshapes:
                blendshapes = result.face_blendshapes[0]

            matrix_available = bool(
                result.facial_transformation_matrixes
            )

            draw_blendshape_panel(
                frame,
                blendshapes
            )

            draw_text(
                frame,
                f"Face landmarks: {len(landmarks)}",
                (10, 25),
                (0, 255, 0)
            )

            draw_text(
                frame,
                f"Blendshapes: {len(blendshapes)}",
                (10, 50),
                (0, 255, 0)
            )

            draw_text(
                frame,
                f"Transformation matrix: "
                f"{'YES' if matrix_available else 'NO'}",
                (10, 75),
                (0, 255, 0)
            )

            draw_text(
                frame,
                "FACE DETECTED",
                (10, 100),
                (0, 255, 0),
                0.55,
                2
            )

        else:

            draw_text(
                frame,
                "NO FACE DETECTED",
                (10, 30),
                (0, 0, 255),
                0.7,
                2
            )

            draw_text(
                frame,
                "Move your face into the camera view.",
                (10, 60),
                (255, 255, 255)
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

        # Test instructions.
        instructions = [
            "TEST EXPRESSIONS:",
            "1. Neutral face",
            "2. Raise eyebrows",
            "3. Close eyes",
            "4. Smile",
            "5. Open mouth",
            "6. Turn head left/right",
            "7. Tilt head up/down"
        ]

        instruction_x = FRAME_WIDTH - 220
        instruction_y = 100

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

    print("\nFace validation closed.")
