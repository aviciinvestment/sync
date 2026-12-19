
import numpy as np
from utils.preprocessing import (
    normalize_hand,
    normalize_two_hands,
    preprocess_sequence
)

# Simulate one frame containing two hands
frame = np.random.rand(2, 21, 3).astype(np.float32)

result = normalize_two_hands(frame)

print("Two-hand frame shape:", result.shape)

# Simulate a recording of 57 frames
sequence = np.random.rand(57, 2, 21, 3).astype(np.float32)

processed = preprocess_sequence(sequence)

print("Processed sequence shape:", processed.shape)
print("Data type:", processed.dtype)
print("Contains NaN:", np.isnan(processed).any())
print("Contains infinity:", np.isinf(processed).any())
