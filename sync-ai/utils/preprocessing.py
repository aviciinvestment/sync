
import numpy as np


def normalize_hand(landmarks):
    """
    Normalize one hand containing 21 landmarks.

    Input:
        landmarks: NumPy array with shape (21, 3)

    Returns:
        Normalized array with shape (63,)
    """

    points = np.asarray(landmarks, dtype=np.float32).copy()

    if points.shape != (21, 3):
        raise ValueError(
            f"Expected shape (21, 3), got {points.shape}"
        )

    # Use wrist as origin
    wrist = points[0].copy()
    points -= wrist

    # Scale using maximum distance from wrist
    scale = np.max(np.linalg.norm(points, axis=1))

    if scale > 0:
        points /= scale

    return points.flatten()


def normalize_landmarks(landmarks):
    """
    Normalize MediaPipe landmark objects.

    Preserves compatibility with the previous function.
    """

    points = np.array(
        [[lm.x, lm.y, lm.z] for lm in landmarks],
        dtype=np.float32
    )

    return normalize_hand(points)


def normalize_two_hands(frame):
    """
    Normalize both hands in one frame.

    Input:
        frame: Array with shape (2, 21, 3)
               Slot 0 = left hand
               Slot 1 = right hand

    Returns:
        Array with shape (126,)

    Missing hands remain zero-filled.
    """

    frame = np.asarray(frame, dtype=np.float32)

    if frame.shape != (2, 21, 3):
        raise ValueError(
            f"Expected shape (2, 21, 3), got {frame.shape}"
        )

    normalized = np.zeros((2, 63), dtype=np.float32)

    for hand_index in range(2):

        hand = frame[hand_index]

        # Missing hands are represented by all-zero landmarks
        if np.all(hand == 0):
            continue

        normalized[hand_index] = normalize_hand(hand)

    return normalized.flatten()


def preprocess_sequence(sequence):
    """
    Preprocess an entire two-hand recording.

    Input:
        sequence: Array with shape (frames, 2, 21, 3)

    Returns:
        Array with shape (frames, 126)
    """

    sequence = np.asarray(sequence, dtype=np.float32)

    if sequence.ndim != 4 or sequence.shape[1:] != (2, 21, 3):
        raise ValueError(
            f"Expected shape (frames, 2, 21, 3), got {sequence.shape}"
        )

    processed = np.array(
        [normalize_two_hands(frame) for frame in sequence],
        dtype=np.float32
    )

    return processed
