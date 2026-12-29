import re
from typing import Any, Optional

from app.dataset import RecordingCandidate, dictionary_lookups, load_candidates


def normalise_text(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", text.lower().strip())
    return " ".join(cleaned.split())


def label_to_phrase(label: str) -> str:
    return normalise_text(str(label).replace("_", " "))


def available_signs() -> list[dict[str, Any]]:
    by_sign_id, by_alias = dictionary_lookups()
    aliases_by_label: dict[str, list[str]] = {}
    for alias, entry in by_alias.items():
        gloss = str(entry.get("gloss") or "").upper().replace(" ", "_")
        aliases_by_label.setdefault(gloss, [])
        if alias not in aliases_by_label[gloss]:
            aliases_by_label[gloss].append(alias)

    all_candidates = load_candidates()
    grouped: dict[str, list[RecordingCandidate]] = {}
    for candidate in all_candidates:
        grouped.setdefault(candidate.label.upper(), []).append(candidate)

    signs: list[dict[str, Any]] = []
    for label in sorted(grouped):
        candidates = grouped[label]
        usable = [c for c in candidates if c.usable]
        best = usable[0] if usable else candidates[0]
        entry = by_sign_id.get(str(best.metadata.get("sign_id") or "")) if best.metadata.get("sign_id") else None
        phrase = label_to_phrase(label)
        aliases = sorted(set(aliases_by_label.get(label, []) + [phrase]))
        signs.append(
            {
                "label": label,
                "phrase": phrase,
                "aliases": aliases,
                "sign_id": best.metadata.get("sign_id"),
                "language": (entry or {}).get("language", "Nigerian Sign Language"),
                "recording_count": len(candidates),
                "usable_recording_count": len(usable),
                "supported": bool(usable),
                "best_recording": best.summary(),
                "linguistic_validation_status": best.linguistic_validation_status,
                "limitation": (
                    None
                    if usable
                    else "No recording meets the minimum technical tracking thresholds."
                ),
            }
        )
    return signs


def resolve_sign(text: str) -> Optional[dict[str, Any]]:
    query = normalise_text(text)
    if not query:
        return None
    signs = available_signs()
    for sign in signs:
        aliases = {normalise_text(alias) for alias in sign["aliases"]}
        if query in aliases:
            return sign
    return None
