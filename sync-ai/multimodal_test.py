
import cv2
import mediapipe as mp
import time

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

CAMERA_INDEX = 2

HAND_MODEL = "models/mediapipe/hand_landmarker.task"
FACE_MODEL = "models/mediapipe/face_landmarker.task"
POSE_MODEL = "models/mediapipe/pose_landmarker.task"

# MediaPipe classes
BaseOptions = mp.tasks.BaseOptions
RunningMode = mp.tasks.vision.RunningMode

HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions

FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions

PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions


# --------------------------------------------------
# LANDMARK CONNECTIONS
# --------------------------------------------------

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]

UPPER_BODY_CONNECTIONS = [
    (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
    (11, 23), (12, 24),
    (23, 24)
]


# --------------------------------------------------
# DRAWING FUNCTIONS
# --------------------------------------------------

def draw_hand(frame, landmarks):
    height, width, _ = frame.shape

    points = []

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)
        points.append((x, y))

        cv2.circle(frame, (x, y), 3, (0, 255, 0), -1)

    for start, end in HAND_CONNECTIONS:
        cv2.line(
            frame,
            points[start],
            points[end],
            (0, 255, 0),
            2
        )


def draw_face(frame, landmarks):
    height, width, _ = frame.shape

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
    height, width, _ = frame.shape

    points = []

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)

        points.append((x, y))

        if landmark.visibility > 0.5:
            cv2.circle(
                frame,
                (x, y),
                4,
                (255, 100, 0),
                -1
            )

    for start, end in UPPER_BODY_CONNECTIONS:
        point_a = landmarks[start]
        point_b = landmarks[end]

        if (
            point_a.visibility > 0.5
            and point_b.visibility > 0.5
        ):
            cv2.line(
                frame,
                points[start],
                points[end],
                (255, 100, 0),
                2
            )


# --------------------------------------------------
# MODEL OPTIONS
# --------------------------------------------------

hand_options = HandLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=HAND_MODEL
    ),
    running_mode=RunningMode.VIDEO,
    num_hands=2
)

face_options = FaceLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=FACE_MODEL
    ),
    running_mode=RunningMode.VIDEO,
    num_faces=1,
    output_face_blendshapes=True
)

pose_options = PoseLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=POSE_MODEL
    ),
    running_mode=RunningMode.VIDEO,
    num_poses=1
)


# --------------------------------------------------
# START CAMERA
# --------------------------------------------------

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_MSMF
)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cap.isOpened():
    raise RuntimeError("Could not open webcam.")

previous_timestamp = 0


# --------------------------------------------------
# RUN ALL THREE MODELS
# --------------------------------------------------

try:

    with (
        HandLandmarker.create_from_options(hand_options) as hand_detector,
        FaceLandmarker.create_from_options(face_options) as face_detector,
        PoseLandmarker.create_from_options(pose_options) as pose_detector
    ):

        while True:

            success, frame = cap.read()

            if not success:
                print("Failed to read webcam frame.")
                break

            timestamp = max(
                previous_timestamp + 1,
                int(time.monotonic() * 1000)
            )

            previous_timestamp = timestamp

            rgb_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb_frame
            )

            # Run hand detection
            hand_result = hand_detector.detect_for_video(
                mp_image,
                timestamp
            )

            # Run face detection
            face_result = face_detector.detect_for_video(
                mp_image,
                timestamp
            )

            # Run body detection
            pose_result = pose_detector.detect_for_video(
                mp_image,
                timestamp
            )

            # --------------------------------------
            # HAND RESULTS
            # --------------------------------------

            hands_count = len(hand_result.hand_landmarks)

            for landmarks in hand_result.hand_landmarks:
                draw_hand(frame, landmarks)

            # --------------------------------------
            # FACE RESULTS
            # --------------------------------------

            faces_count = len(face_result.face_landmarks)

            for landmarks in face_result.face_landmarks:
                draw_face(frame, landmarks)

            # --------------------------------------
            # BODY RESULTS
            # --------------------------------------

            poses_count = len(pose_result.pose_landmarks)

            for landmarks in pose_result.pose_landmarks:
                draw_pose(frame, landmarks)

            # --------------------------------------
            # DISPLAY DETECTION STATUS
            # --------------------------------------

            cv2.putText(
                frame,
                f"Hands detected: {hands_count}/2",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

            cv2.putText(
                frame,
                f"Face detected: {faces_count}",
                (20, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 0, 255),
                2
            )

            cv2.putText(
                frame,
                f"Body detected: {poses_count}",
                (20, 110),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 100, 0),
                2
            )

            cv2.imshow(
                "NSL Multimodal Detection",
                frame
            )

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

finally:
    cap.release()
    cv2.destroyAllWindows()
