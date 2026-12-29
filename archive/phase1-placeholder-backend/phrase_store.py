
from typing import Optional


# Initial development dataset.
# These are placeholders, NOT verified NSL translations.
PHRASE_STORE = {
    "hello": {
        "phrase": "hello",
        "animation_id": "hello_001",
    },
    "thank you": {
        "phrase": "thank you",
        "animation_id": "thank_you_001",
    },
    "good morning": {
        "phrase": "good morning",
        "animation_id": "good_morning_001",
    },
}


def get_phrase(text: str) -> Optional[dict]:
    """Find an exact phrase in the current phrase store."""
    normalized_text = " ".join(text.lower().strip().split())

    return PHRASE_STORE.get(normalized_text)
