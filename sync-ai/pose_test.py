
import cv2
import mediapipe as mp
import time

CAMERA_INDEX = 2
MODEL_PATH = "models/mediapipe/pose_landmarker.task"

BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode

options = PoseLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=MODEL_PATH),
    running_mode=RunningMode.VIDEO,
    num_poses=1,
    output_segmentation_masks=False
)

cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cap.isOpened():
    raise RuntimeError("Could not open webcam.")

previous_timestamp = 0

# Upper-body connections for visualization
UPPER_BODY_CONNECTIONS = [
    (11, 12),  # Shoulders
    (11, 13),  # Left shoulder to elbow
    (13, 15),  # Left elbow to wrist
    (12, 14),  # Right shoulder to elbow
    (14, 16),  # Right elbow to wrist
    (11, 23),  # Left shoulder to hip
    (12, 24),  # Right shoulder to hip
    (23, 24)   # Hips
]

try:
    with PoseLandmarker.create_from_options(options) as landmarker:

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

            result = landmarker.detect_for_video(
                mp_image,
                timestamp
            )

            if result.pose_landmarks:

                landmarks = result.pose_landmarks[0]

                height, width, _ = frame.shape

                # Draw visible landmarks
                for landmark in landmarks:
                    if landmark.visibility > 0.5:
                        x = int(landmark.x * width)
                        y = int(landmark.y * height)

                        cv2.circle(
                            frame,
                            (x, y),
                            5,
                            (0, 255, 0),
                            -1
                        )

                # Draw upper-body connections
                for start, end in UPPER_BODY_CONNECTIONS:
                    point_a = landmarks[start]
                    point_b = landmarks[end]

                    if (
                        point_a.visibility > 0.5
                        and point_b.visibility > 0.5
                    ):
                        x1 = int(point_a.x * width)
                        y1 = int(point_a.y * height)

                        x2 = int(point_b.x * width)
                        y2 = int(point_b.y * height)

                        cv2.line(
                            frame,
                            (x1, y1),
                            (x2, y2),
                            (255, 0, 0),
                            3
                        )

                cv2.putText(
                    frame,
                    f"Pose landmarks: {len(landmarks)}",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 255, 0),
                    2
                )

            else:
                cv2.putText(
                    frame,
                    "No body detected",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 0, 255),
                    2
                )

            cv2.imshow(
                "NSL - Body Landmark Detection",
                frame
            )

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

finally:
    cap.release()
    cv2.destroyAllWindows()
