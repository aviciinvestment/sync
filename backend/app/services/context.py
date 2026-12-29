"""Contextual understanding layer.

This layer produces a structured interpretation. It never fabricates NSL signs;
it only describes meaning/intent for the translation layer.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Optional

from pydantic import BaseModel, Field


class ContextInterpretation(BaseModel):
    original_text: str
    normalized_text: str
    detected_language: Optional[str] = "en"
    speaker_intent: str = "statement"
    meaning_summary: str
    entities: list[str] = Field(default_factory=list)
    time_references: list[str] = Field(default_factory=list)
    negation: bool = False
    question: bool = False
    command: bool = False
    conditional: bool = False
    idioms: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    confidence: float = 0.4
    source: str = "rule_based"
    notes: list[str] = Field(default_factory=list)


def _normalize(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip())
    return cleaned


def _rule_based(text: str, previous_context: Optional[list[str]] = None) -> ContextInterpretation:
    raw = _normalize(text)
    lower = raw.lower()
    question = lower.endswith("?") or lower.startswith(("can ", "could ", "do ", "does ", "did ", "is ", "are ", "will ", "would ", "what ", "when ", "where ", "who ", "how ", "why "))
    command = bool(re.match(r"^(please\s+)?(come|go|sit|stand|stop|wait|look|bring|give|help|open|close|call)\b", lower))
    negation = bool(re.search(r"\b(not|no|never|don't|dont|can't|cant|won't|wont|isn't|isnt|aren't|arent)\b", lower))
    conditional = bool(re.search(r"\b(if|unless|when|as long as)\b", lower))
    intent = "question" if question else "command" if command else "statement"

    idioms: list[str] = []
    idiom_map = {
        "in a minute": "shortly / very soon",
        "hold on": "wait briefly",
        "hang on": "wait briefly",
        "as soon as possible": "urgently / very soon",
    }
    for phrase, meaning in idiom_map.items():
        if phrase in lower:
            idioms.append(f"'{phrase}' may mean '{meaning}'")

    time_refs = [m.group(0) for m in re.finditer(r"\b(today|tomorrow|yesterday|tonight|now|soon|later|morning|afternoon|evening|night|in\s+\d+\s+\w+|next\s+\w+)\b", lower)]
    entities = [m.group(0) for m in re.finditer(r"\b[A-Z][a-z]{2,}\b", raw)]

    ambiguities: list[str] = []
    if idioms:
        ambiguities.append("Idiomatic expression detected; meaning may depend on context.")
    if len(lower.split()) > 12:
        ambiguities.append("Long sentence may contain multiple clauses that need NSL restructuring.")
    if not raw:
        ambiguities.append("No speech content provided.")

    meaning = raw
    if "in a minute" in lower:
        meaning = "The speaker intends to arrive or act very soon."
    elif "how are you" in lower:
        meaning = "The speaker is asking about the listener's wellbeing."

    notes = [
        "Rule-based interpretation only (no external LLM configured).",
        "NSL linguistic validation is still required before production use.",
    ]
    if previous_context:
        notes.append("Previous context was provided but not used to override the current sentence meaning.")

    return ContextInterpretation(
        original_text=text,
        normalized_text=raw,
        detected_language="en",
        speaker_intent=intent,
        meaning_summary=meaning,
        entities=entities,
        time_references=time_refs,
        negation=negation,
        question=question,
        command=command,
        conditional=conditional,
        idioms=idioms,
        ambiguities=ambiguities,
        confidence=0.45 if raw else 0.0,
        source="rule_based",
        notes=notes,
    )


def _llm_interpret(text: str, previous_context: Optional[list[str]] = None) -> Optional[ContextInterpretation]:
    provider = os.getenv("SYNC_LLM_PROVIDER", "none").strip().lower()
    if provider in {"", "none", "disabled"}:
        return None
    if provider != "openai_compatible":
        return _rule_based(text, previous_context).model_copy(update={
            "notes": [
                f"SYNC_LLM_PROVIDER='{provider}' is not implemented; fell back to rule-based interpretation.",
                "NSL linguistic validation is still required before production use.",
            ]
        })

    api_key = os.getenv("SYNC_LLM_API_KEY", "").strip()
    base_url = os.getenv("SYNC_LLM_BASE_URL", "").strip()
    model = os.getenv("SYNC_LLM_MODEL", "").strip()
    if not (api_key and base_url and model):
        return _rule_based(text, previous_context).model_copy(update={
            "notes": [
                "SYNC_LLM_PROVIDER=openai_compatible but SYNC_LLM_API_KEY/BASE_URL/MODEL is incomplete; fell back to rule-based interpretation.",
            ]
        })

    try:
        import httpx
    except Exception:
        return _rule_based(text, previous_context)

    system = (
        "You extract meaning for Nigerian Sign Language translation. "
        "Return JSON only with keys: detected_language,speaker_intent,meaning_summary,"
        "entities,time_references,negation,question,command,conditional,idioms,ambiguities,confidence,notes. "
        "Do not invent missing facts. Distinguish what was said from inferred meaning in notes/ambiguities."
    )
    user = {
        "text": text,
        "previous_context": (previous_context or [])[-3:],
        "instruction": "Interpret the current text. Do not let previous context override explicit meaning in current text.",
    }
    try:
        resp = httpx.post(
            base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user)},
                ],
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        base = _rule_based(text, previous_context)
        return ContextInterpretation(
            original_text=text,
            normalized_text=base.normalized_text,
            detected_language=data.get("detected_language") or base.detected_language,
            speaker_intent=data.get("speaker_intent") or base.speaker_intent,
            meaning_summary=str(data.get("meaning_summary") or base.meaning_summary),
            entities=[str(x) for x in (data.get("entities") or [])],
            time_references=[str(x) for x in (data.get("time_references") or [])],
            negation=bool(data.get("negation", base.negation)),
            question=bool(data.get("question", base.question)),
            command=bool(data.get("command", base.command)),
            conditional=bool(data.get("conditional", base.conditional)),
            idioms=[str(x) for x in (data.get("idioms") or [])],
            ambiguities=[str(x) for x in (data.get("ambiguities") or [])],
            confidence=float(data.get("confidence", 0.6)),
            source="llm_openai_compatible",
            notes=[str(x) for x in (data.get("notes") or [])] + ["LLM output requires NSL linguistic review."],
        )
    except Exception:
        return _rule_based(text, previous_context).model_copy(update={
            "notes": [
                "LLM interpretation failed; fell back to rule-based interpretation.",
                "NSL linguistic validation is still required before production use.",
            ]
        })


def interpret_text(text: str, previous_context: Optional[list[str]] = None) -> ContextInterpretation:
    if not _normalize(text):
        return ContextInterpretation(
            original_text=text,
            normalized_text="",
            meaning_summary="No text provided.",
            ambiguities=["Empty input."],
            confidence=0.0,
            source="rule_based",
        )
    llm = _llm_interpret(text, previous_context)
    return llm or _rule_based(text, previous_context)
