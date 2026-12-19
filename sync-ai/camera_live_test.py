
import cv2
import mediapipe as mp
import time

from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# -----------------------------
# CONFIGURATION
# -----------------------------

CAMERA_INDEX = 2
MODEL_PATH = "models/mediapipe/hand_landmarker.task"
MAX_HANDS = 2


# -----------------------------
# INITIALIZE MEDIAPIPE
# -----------------------------

base_options = python.BaseOptions(
    model_asset_path=MODEL_PATH
)

options = vision.HandLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_hands=MAX_HANDS
)

landmarker = vision.HandLandmarker.create_from_options(options)


# -----------------------------
# OPEN CAMERA
# -----------------------------

cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cap.isOpened():
    landmarker.close()
    raise RuntimeError("Could not open webcam.")

print("Camera started.")
print("Maximum hands:", MAX_HANDS)


# -----------------------------
# DRAW HAND LANDMARKS
# -----------------------------

def draw_hand(frame, landmarks, connections):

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


# -----------------------------
# LIVE DETECTION
# -----------------------------

try:

    while True:

        ret, frame = cap.read()

        if not ret:
            print("Frame capture failed.")
            break

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb
        )

        timestamp = int(time.monotonic() * 1000)

        result = landmarker.detect_for_video(
            mp_image,
            timestamp
        )

        hand_count = len(result.hand_landmarks)

        for hand_landmarks in result.hand_landmarks:

            draw_hand(
                frame,
                hand_landmarks,
                mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS
            )

        cv2.putText(
            frame,
            f"Hands detected: {hand_count}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            "Press Q to quit",
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )

        cv2.imshow(
            "Two-Hand MediaPipe Detection",
            frame
        )

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:

    cap.release()
    landmarker.close()
    cv2.destroyAllWindows()

    print("Camera stopped.")
