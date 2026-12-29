 
from app.phrase_store import get_phrase


def retrieve_signs(text: str) -> dict:
    """
    Retrieve a matching sign phrase from the current phrase store.

    This is an exact-match baseline, not an AI translation model.
    """

    result = get_phrase(text)

    if result is None:
        return {
            "matched": False,
            "sign_units": [],
            "confidence": None,
            "message": "No matching phrase found.",
        }

    return {
        "matched": True,
        "sign_units": [
            {
                "phrase": result["phrase"],
                "animation_id": result["animation_id"],
                "duration": None,
            }
        ],
        "confidence": 1.0,
        "message": "Exact phrase match found.",
    }
