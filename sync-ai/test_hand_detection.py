import cv2
import mediapipe as mp

image_path = "data/nsl/test_images/hand_test.jpg"
model_path = "models/mediapipe/hand_landmarker.task"

# Load image
image = cv2.imread(image_path)

if image is None:
    raise FileNotFoundError(f"Could not load image: {image_path}")

# Convert BGR to RGB
rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

# Prepare MediaPipe image
mp_image = mp.Image(
    image_format=mp.ImageFormat.SRGB,
    data=rgb_image
)

# Configure Hand Landmarker
options = mp.tasks.vision.HandLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(
        model_asset_path=model_path
    ),
    running_mode=mp.tasks.vision.RunningMode.IMAGE,
    num_hands=2
)

# Detect hands
with mp.tasks.vision.HandLandmarker.create_from_options(options) as landmarker:
    results = landmarker.detect(mp_image)

    print("Hands detected:", len(results.hand_landmarks))

    for index, hand in enumerate(results.hand_landmarks):
        print(f"\nHand {index + 1}:")
        print("Landmarks:", len(hand))

        for landmark_index, landmark in enumerate(hand):
            print(
                f"Point {landmark_index}: "
                f"x={landmark.x:.4f}, "
                f"y={landmark.y:.4f}, "
                f"z={landmark.z:.4f}"
            )