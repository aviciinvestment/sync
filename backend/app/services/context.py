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
    context_used: bool = False
    resolved_references: list[str] = Field(default_factory=list)
    resolved_meaning: str = ""
    context_notes: list[str] = Field(default_factory=list)


_STOP_ENTITIES = {
    "The", "This", "That", "These", "Those", "There", "Here", "When", "Where",
    "What", "Who", "How", "Why", "Today", "Tomorrow", "Yesterday", "Tonight",
    "Morning", "Afternoon", "Evening", "Night", "Hello", "Please", "Thank",
    "Good", "Sorry", "Yes", "Maybe", "Could", "Would", "Should", "Will",
    "Have", "Has", "Had", "Can", "Did", "Does", "Are", "Was", "Were", "Went",
    "Some", "Very", "Just", "Also", "Then", "After", "Before", "Because",
}

_LOC_PATTERN = (
    r"\b(?:to|at|in|near|from|visited|visit|the)\s+"
    r"(bank|clinic|market|school|hospital|house|office|store|church|mosque|"
    r"airport|station|library|restaurant|hotel|pharmacy)\b"
)
_FINANCIAL_PATTERN = (
    r"\b(money|deposit|deposited|withdraw|withdrew|account|cash|loan|"
    r"transaction|transactions|savings|transfer|atm|salary|pay|paid)\b"
)
_RIVER_PATTERN = r"\b(river|water|fish|fishing|boat|swim|shore|stream|flood|mud)\b"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _rule_based(text: str, previous_context: Optional[list[Any]] = None) -> ContextInterpretation:
    raw = _normalize(text)
    lower = raw.lower()
    question = lower.endswith("?") or lower.startswith((
        "can ", "could ", "do ", "does ", "did ", "is ", "are ", "will ",
        "would ", "what ", "when ", "where ", "who ", "how ", "why ",
    ))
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
    for phrase, meaning_gloss in idiom_map.items():
        if phrase in lower:
            idioms.append(f"'{phrase}' may mean '{meaning_gloss}'")

    time_refs = [
        m.group(0)
        for m in re.finditer(
            r"\b(today|tomorrow|yesterday|tonight|now|soon|later|morning|afternoon|evening|night|in\s+\d+\s+\w+|next\s+\w+)\b",
            lower,
        )
    ]
    entities = [
        m.group(0)
        for m in re.finditer(r"\b[A-Z][a-z]{2,}\b", raw)
        if m.group(0) not in _STOP_ENTITIES
    ]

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

    resolved_references: list[str] = []
    context_notes: list[str] = []
    context_used = False
    resolved_meaning = meaning

    prior_texts: list[str] = []
    prior_entities: list[str] = []
    prior_locations: list[str] = []
    if previous_context:
        for item in previous_context[-6:]:
            if isinstance(item, dict):
                prior_texts.append(str(item.get("text") or item.get("original_text") or ""))
                for x in (item.get("entities") or []):
                    sx = str(x)
                    if sx not in _STOP_ENTITIES and sx not in prior_entities:
                        prior_entities.append(sx)
                interp = item.get("interpretation") or {}
                if isinstance(interp, dict):
                    for x in (interp.get("entities") or []):
                        sx = str(x)
                        if sx not in _STOP_ENTITIES and sx not in prior_entities:
                            prior_entities.append(sx)
                    for x in (interp.get("locations") or []):
                        sl = str(x).lower()
                        if sl and sl not in prior_locations:
                            prior_locations.append(sl)
            else:
                prior_texts.append(str(item))
        prior_text = " ".join(prior_texts)
        prior_lower = prior_text.lower()
        for match in re.finditer(_LOC_PATTERN, prior_lower):
            loc = match.group(1)
            if loc not in prior_locations:
                prior_locations.append(loc)
        for match in re.finditer(r"\b[A-Z][a-z]{2,}\b", prior_text):
            ent = match.group(0)
            if ent not in _STOP_ENTITIES and ent not in prior_entities:
                prior_entities.append(ent)
    else:
        prior_lower = ""

    last_location = prior_locations[-1] if prior_locations else None
    last_entity = prior_entities[-1] if prior_entities else None

    has_bank = bool(re.search(r"\bbank\b", lower))
    current_financial = bool(re.search(_FINANCIAL_PATTERN, lower))
    prior_financial = bool(re.search(_FINANCIAL_PATTERN, prior_lower))
    current_river = bool(re.search(_RIVER_PATTERN, lower))
    prior_river = bool(re.search(_RIVER_PATTERN, prior_lower))

    if has_bank:
        if current_financial:
            resolved_references.append("bank -> financial institution (from current sentence)")
            context_notes.append("BANK was identified as a financial institution from financial terms in this message.")
        elif prior_financial and not current_river:
            resolved_references.append("bank -> financial institution (from previous financial context)")
            context_notes.append("BANK was resolved as a financial institution using earlier conversation context, not a riverbank.")
            context_used = True
        elif prior_river and not current_financial:
            resolved_references.append("bank -> riverbank (from previous river/water context)")
            context_notes.append("BANK was resolved as a riverbank using earlier conversation context.")
            context_used = True
        elif not current_river:
            ambiguities.append(
                "Ambiguous word 'bank': insufficient context to determine whether this means a financial institution or a riverbank. Clarification is recommended."
            )

    location_resolved = False
    for pronoun in ("there", "here"):
        if re.search(rf"\b{pronoun}\b", lower):
            if last_location:
                resolved_references.append(f"{pronoun} -> {last_location} (location from previous message)")
                resolved_meaning = re.sub(rf"\b{pronoun}\b", last_location, resolved_meaning, flags=re.IGNORECASE)
                context_notes.append(f"'{pronoun}' was resolved to '{last_location}' from earlier conversation context.")
                context_used = True
                location_resolved = True
            else:
                ambiguities.append(
                    f"Reference '{pronoun}' has no matching location in the current conversation context."
                )
            break

    if not location_resolved:
        pron_match = re.search(r"\b(it|that|them|he|she|his|her)\b", lower)
        if pron_match:
            pron_word = pron_match.group(1)
            if last_entity:
                resolved_references.append(f"{pron_word} -> {last_entity} (entity from previous message)")
                context_notes.append(f"'{pron_word}' was linked to '{last_entity}' from earlier conversation context.")
                context_used = True
            elif not re.search(r"\bit\s+(is|was|will\s+be)\b", lower):
                ambiguities.append("Pronoun reference detected without sufficient prior context to resolve it unambiguously.")

    if context_used:
        meaning = f"{raw} (Resolved: {'; '.join(resolved_references)})"
        notes.append("Conversation context was applied to resolve references before gloss generation.")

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
        confidence=0.6 if (raw and context_used) else (0.45 if raw else 0.0),
        source="rule_based",
        notes=notes,
        context_used=context_used,
        resolved_references=resolved_references,
        resolved_meaning=resolved_meaning or raw,
        context_notes=context_notes,
    )


def _llm_interpret(text: str, previous_context: Optional[list[Any]] = None) -> Optional[ContextInterpretation]:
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
        "You extract structured semantic meaning for Nigerian Sign Language (NSL) translation. "
        "Return JSON only with keys: detected_language,speaker_intent,meaning_summary,resolved_meaning,"
        "resolved_references,entities,time_references,negation,question,command,conditional,idioms,"
        "ambiguities,confidence,notes. "
        "Use previous_context ONLY to resolve pronouns, references, and ambiguous words in the current message. "
        "Do not answer questions like a chatbot and do not invent missing facts or NSL signs."
    )
    user = {
        "text": text,
        "previous_context": (previous_context or [])[-6:],
        "instruction": "Interpret the current text for NSL gloss generation. Keep resolved_meaning as clean resolved text without bracketed metadata.",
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
        llm_refs = [str(x) for x in (data.get("resolved_references") or [])]
        merged_refs = list(dict.fromkeys(base.resolved_references + llm_refs))
        llm_resolved = str(data.get("resolved_meaning") or "").strip()
        resolved_meaning = llm_resolved or base.resolved_meaning or str(data.get("meaning_summary") or base.meaning_summary)
        return ContextInterpretation(
            original_text=text,
            normalized_text=base.normalized_text,
            detected_language=data.get("detected_language") or base.detected_language,
            speaker_intent=data.get("speaker_intent") or base.speaker_intent,
            meaning_summary=str(data.get("meaning_summary") or base.meaning_summary),
            entities=[str(x) for x in (data.get("entities") or base.entities)],
            time_references=[str(x) for x in (data.get("time_references") or base.time_references)],
            negation=bool(data.get("negation", base.negation)),
            question=bool(data.get("question", base.question)),
            command=bool(data.get("command", base.command)),
            conditional=bool(data.get("conditional", base.conditional)),
            idioms=[str(x) for x in (data.get("idioms") or base.idioms)],
            ambiguities=[str(x) for x in (data.get("ambiguities") or base.ambiguities)],
            confidence=float(data.get("confidence", 0.6)),
            source="llm_openai_compatible",
            notes=[str(x) for x in (data.get("notes") or [])] + ["LLM output requires NSL linguistic review."],
            context_used=base.context_used or bool(llm_refs),
            resolved_references=merged_refs,
            resolved_meaning=resolved_meaning,
            context_notes=base.context_notes,
        )
    except Exception:
        return _rule_based(text, previous_context).model_copy(update={
            "notes": [
                "LLM interpretation failed; fell back to rule-based interpretation.",
                "NSL linguistic validation is still required before production use.",
            ]
        })


def interpret_text(text: str, previous_context: Optional[list[Any]] = None) -> ContextInterpretation:
    if not _normalize(text):
        return ContextInterpretation(
            original_text=text,
            normalized_text="",
            meaning_summary="No text provided.",
            ambiguities=["Empty input."],
            confidence=0.0,
            source="rule_based",
            resolved_meaning="",
        )
    llm = _llm_interpret(text, previous_context)
    return llm or _rule_based(text, previous_context)
