"""NSL gloss translation and sign resolution.

This is intentionally conservative: it only resolves glosses that exist in the
current dictionary/recorded dataset. It never fabricates NSL signs.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from app.dataset import select_recording
from app.services.context import ContextInterpretation
from app.sign_lookup import available_signs, normalise_text, resolve_sign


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
        }


def _candidate_phrases(text: str) -> list[str]:
    normalized = normalise_text(text)
    if not normalized:
        return []
    candidates: list[str] = [normalized]
    # keep simple phrase chunks; this is not NSL grammar generation
    tokens = normalized.split()
    # prefer known multi-word phrases first by checking full text, then bigrams, then unigrams
    for size in (4, 3, 2, 1):
        if len(tokens) < size:
            continue
        for i in range(len(tokens) - size + 1):
            chunk = " ".join(tokens[i : i + size])
            if chunk not in candidates:
                candidates.append(chunk)
    return candidates


def translate_to_sign_units(interpretation: ContextInterpretation) -> dict[str, Any]:
    text = interpretation.normalized_text
    supported_signs = available_signs()
    resolved: list[ResolvedSign] = []
    unsupported: list[str] = []
    matched_labels: set[str] = set()

    # First pass: exact/alias phrase resolution against supported signs (longest aliases first).
    alias_index: list[tuple[str, dict[str, Any]]] = []
    for sign in supported_signs:
        for alias in sign.get("aliases", []):
            norm = normalise_text(alias)
            if norm:
                alias_index.append((norm, sign))
    alias_index.sort(key=lambda item: len(item[0]), reverse=True)

    remaining = f" {text} "
    for alias, sign in alias_index:
        if not sign.get("supported"):
            continue
        needle = f" {alias} "
        if needle not in remaining:
            continue
        label = sign["label"]
        if label in matched_labels:
            remaining = remaining.replace(needle, " ")
            continue
        chosen, _ = select_recording(label)
        if chosen is None:
            continue
        matched_labels.add(label)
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
            )
        )
        remaining = remaining.replace(needle, " ")

    leftover = [t for t in normalise_text(remaining).split() if t]
    # Conservative fallback: try leftover tokens/chunks only when they map to a known sign.
    for chunk in _candidate_phrases(" ".join(leftover)):
        sign = resolve_sign(chunk)
        if not sign or not sign.get("supported"):
            continue
        label = sign["label"]
        if label in matched_labels:
            continue
        chosen, _ = select_recording(label)
        if chosen is None:
            continue
        matched_labels.add(label)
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
            )
        )

    # Anything not represented by a known sign is explicitly unsupported (no fabrication).
    if not resolved:
        unsupported = [text] if text else []
    else:
        # report meaningful leftover tokens as unsupported
        noise = {"a", "an", "the", "to", "is", "am", "are", "i", "you", "me", "my", "your", "please", "in", "be", "there"}
        unsupported = [t for t in leftover if t not in noise]

    status = "matched" if resolved and not unsupported else "partial" if resolved else "unsupported"
    if not supported_signs:
        status = "unsupported"

    message_parts = []
    if resolved:
        message_parts.append(f"Resolved {len(resolved)} known NSL sign(s) from recorded data.")
    if unsupported:
        message_parts.append(
            "Some words/phrases have no verified NSL sign recording and were not fabricated: "
            + ", ".join(unsupported[:12])
            + ("..." if len(unsupported) > 12 else "")
        )
    if not resolved and not message_parts:
        message_parts.append("No verified NSL sign recording matched this input.")

    return {
        "status": status,
        "gloss_sequence": [r.gloss for r in resolved],
        "sign_units": [r.to_unit() for r in resolved],
        "unsupported_tokens": unsupported,
        "supported_sign_count": len([s for s in supported_signs if s.get("supported")]),
        "message": " ".join(message_parts),
    }
