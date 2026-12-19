
import numpy as np
from pathlib import Path

DATA_DIR = Path("data/raw")

files = list(DATA_DIR.rglob("*.npz"))

print(f"\nTotal saved recordings: {len(files)}")

for file in files:

    data = np.load(file)

    landmarks = data["landmarks"]
    label = data["label"].item()
    detected_frames = int(data["detected_frames"])
    detection_rate = float(data["detection_rate"])

    print("\n----------------------------")
    print("File:", file.name)
    print("Label:", label)
    print("Shape:", landmarks.shape)
    print("Detected frames:", detected_frames)
    print("Detection rate:", f"{detection_rate * 100:.1f}%")
    print("Data type:", landmarks.dtype)
    print("Contains NaN:", np.isnan(landmarks).any())
    print("Contains infinity:", np.isinf(landmarks).any())
