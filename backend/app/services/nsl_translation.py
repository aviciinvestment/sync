"""NSL gloss translation and sign resolution.

This is intentionally conservative: it only resolves glosses that exist in the
current dictionary/recorded dataset. It never fabricates NSL signs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.dataset import select_recording
from app.services.context import ContextInterpretation
from app.sign_lookup import available_signs, normalise_text


@dataclass
class ResolvedSign:
    gloss: str
    label: str | None
    sign_id: str | None
    supported: bool
    recording_id: str | None
    animation_endpoint: str | None
    duration_seconds: float | None
    quality_status: str | None
    linguistic_validation_status: str | None
    reason: str
    validation_status: str
    provenance: str

    def to_unit(self) -> dict[str, Any]:
        return {
            "phrase": self.gloss,
            "label": self.label,
            "sign_id": self.sign_id,
            "recording_id": self.recording_id,
            "animation_id": self.recording_id,
            "animation_endpoint": self.animation_endpoint,
            "duration": self.duration_seconds,
            "quality_status": self.quality_status,
            "linguistic_validation_status": self.linguistic_validation_status,
            "message": self.reason,
            "validation_status": self.validation_status,
            "provenance": self.provenance,
        }

    def to_gloss_entry(self) -> dict[str, Any]:
        return {
            "gloss": self.gloss,
            "source": "recorded_dataset",
            "validation_status": self.validation_status,
            "provenance": self.provenance,
            "supported": self.supported,
            "recording_id": self.recording_id,
            "note": self.reason,
        }


def _validation_for(candidate_metadata: dict[str, Any], linguistic_status: str | None) -> tuple[str, str]:
    ls = (linguistic_status or "unreviewed").lower()
    if ls == "approved":
        return "linguistically_approved", "dictionary_review:approved"
    sign_id = candidate_metadata.get("sign_id")
    if sign_id:
        return "technical_match_unvalidated", f"dataset_recording:{sign_id}"
    return "technical_match_unvalidated", "dataset_recording:unlinked_sign"


def translate_to_sign_units(interpretation: ContextInterpretation) -> dict[str, Any]:
    source_text = interpretation.normalized_text
    text = (
        normalise_text(interpretation.resolved_meaning or source_text)
        if interpretation.context_used
        else normalise_text(source_text)
    )
    supported_signs = available_signs()
    resolved: list[ResolvedSign] = []
    unsupported: list[str] = []
    matched_labels: set[str] = set()

    # Build alias lookup for supported signs only.
    alias_to_sign: dict[str, dict[str, Any]] = {}
    max_alias_len = 1
    for sign in supported_signs:
        if not sign.get("supported"):
            continue
        for alias in sign.get("aliases", []):
            norm = normalise_text(alias)
            if norm:
                alias_to_sign[norm] = sign
                max_alias_len = max(max_alias_len, len(norm.split()))

    tokens = text.split()
    i = 0
    while i < len(tokens):
        match: tuple[int, dict[str, Any]] | None = None
        # Prefer longest phrase at the same original position.
        for size in range(min(max_alias_len, len(tokens) - i), 0, -1):
            chunk = " ".join(tokens[i : i + size])
            sign = alias_to_sign.get(chunk)
            if sign:
                match = (size, sign)
                break
        if match is None:
            # Keep the original token as explicitly unmatched (no silent drop).
            unsupported.append(tokens[i])
            i += 1
            continue

        size, sign = match
        label = sign["label"]
        if label not in matched_labels:
            chosen, _ = select_recording(label)
            if chosen is not None:
                matched_labels.add(label)
                validation_status, provenance = _validation_for(chosen.metadata, chosen.linguistic_validation_status)
                resolved.append(
                    ResolvedSign(
                        gloss=sign["phrase"].upper(),
                        label=label,
                        sign_id=sign.get("sign_id"),
                        supported=True,
                        recording_id=chosen.recording_id,
                        animation_endpoint=f"/signs/{label}/animation?recording_id={chosen.recording_id}",
                        duration_seconds=round(chosen.duration_ms / 1000.0, 3),
                        quality_status=chosen.metadata.get("quality_status") or "unknown",
                        linguistic_validation_status=chosen.linguistic_validation_status,
                        reason="Matched to an existing recorded NSL sign (technical match; linguistic review still required).",
                        validation_status=validation_status,
                        provenance=provenance,
                    )
                )
            else:
                unsupported.extend(tokens[i : i + size])
        i += size

    # Do not discard meaningful unmatched tokens. Only drop empty strings.
    unsupported = [t for t in unsupported if t]

    status = "matched" if resolved and not unsupported else "partial" if resolved else "unsupported"
    if not supported_signs:
        status = "unsupported"

    message_parts = []
    if interpretation.context_used and interpretation.resolved_references:
        message_parts.append(
            "Applied conversation context: " + "; ".join(interpretation.resolved_references) + "."
        )
    if resolved:
        message_parts.append(f"Resolved {len(resolved)} known NSL sign(s) from recorded data.")
    if unsupported:
        message_parts.append(
            "Some words/phrases have no verified NSL sign recording and were not fabricated: "
            + ", ".join(unsupported[:12])
            + ("..." if len(unsupported) > 12 else "")
        )
    if interpretation.ambiguities:
        message_parts.append(
            "Uncertainty/ambiguity noted: " + "; ".join(interpretation.ambiguities[:3])
        )
    if not resolved and not message_parts:
        message_parts.append("No verified NSL sign recording matched this input.")

    gloss_entries = [r.to_gloss_entry() for r in resolved]
    for token in unsupported:
        gloss_entries.append({
            "gloss": token.upper(),
            "source": "input_text",
            "validation_status": "unsupported_unvalidated",
            "provenance": "no_recorded_nsl_match",
            "supported": False,
            "recording_id": None,
            "note": "No verified recorded NSL sign found; not fabricated.",
        })

    return {
        "status": status,
        "gloss_sequence": [r.gloss for r in resolved],
        "gloss_entries": gloss_entries,
        "sign_units": [r.to_unit() for r in resolved],
        "unsupported_tokens": unsupported,
        "supported_sign_count": len([s for s in supported_signs if s.get("supported")]),
        "message": " ".join(message_parts),
        "translation_note": "Glosses are ordered by matched phrases as they appear in the input; this is not validated NSL grammar or word order.",
        "context_resolution": {
            "context_used": interpretation.context_used,
            "resolved_references": interpretation.resolved_references,
            "resolved_meaning": interpretation.resolved_meaning,
            "context_notes": interpretation.context_notes,
            "ambiguities": interpretation.ambiguities,
            "gloss_input_text": text,
        },
    }
