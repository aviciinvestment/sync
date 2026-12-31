"""Persistent conversation storage and conversation-specific context management."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from prisma import Json

from app.db import run_db

CONTEXT_WINDOW = 6


def _iso(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _as_dict(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return None


def _to_message(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "conversation_id": row.conversationId,
        "role": row.role,
        "input_text": row.inputText,
        "transcript_text": row.transcriptText,
        "audio_file_name": row.audioFileName,
        "transcription": _as_dict(row.transcriptionJson),
        "interpretation": _as_dict(row.interpretationJson),
        "translation": _as_dict(row.translationJson),
        "created_at": _iso(row.createdAt),
    }


def _to_summary(row: Any, count: int = 0) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "created_at": _iso(row.createdAt),
        "updated_at": _iso(row.updatedAt),
        "message_count": count,
    }


def _title_from_text(text: str) -> str:
    clean = " ".join(text.strip().split())
    if not clean:
        return "New conversation"
    return clean[:60] + ("..." if len(clean) > 60 else "")


async def _create(title: str) -> dict[str, Any]:
    from app.db import _get_client

    client = await _get_client()
    row = await client.conversation.create(data={"title": title, "contextJson": Json({"entities": [], "locations": [], "recent": []})})
    return _to_summary(row)


def create_conversation(title: Optional[str] = None) -> dict[str, Any]:
    return run_db(_create(title.strip() if title and title.strip() else "New conversation"))


async def _list() -> list[dict[str, Any]]:
    from app.db import _get_client

    client = await _get_client()
    rows = await client.conversation.find_many(order=[{"updatedAt": "desc"}])
    counts = await client.message.group_by(by=["conversationId"], count=True)
    count_map: dict[str, int] = {}
    for item in counts:
        raw_count = item.get("_count", 0)
        if isinstance(raw_count, dict):
            val = raw_count.get("_all", raw_count.get("conversationId", 0))
        else:
            val = raw_count
        count_map[item["conversationId"]] = int(val or 0)
    return [_to_summary(row, count_map.get(row.id, 0)) for row in rows]


def list_conversations() -> list[dict[str, Any]]:
    return run_db(_list())


async def _get(conversation_id: str) -> Optional[dict[str, Any]]:
    from app.db import _get_client

    client = await _get_client()
    row = await client.conversation.find_unique(where={"id": conversation_id})
    if row is None:
        return None
    msgs = await client.message.find_many(where={"conversationId": conversation_id}, order=[{"createdAt": "asc"}])
    return {
        **_to_summary(row, len(msgs)),
        "context": _as_dict(row.contextJson) or {},
        "messages": [_to_message(m) for m in msgs],
    }


def get_conversation(conversation_id: str) -> Optional[dict[str, Any]]:
    return run_db(_get(conversation_id))


async def _rename(conversation_id: str, title: str) -> Optional[dict[str, Any]]:
    from app.db import _get_client

    client = await _get_client()
    existing = await client.conversation.find_unique(where={"id": conversation_id})
    if existing is None:
        return None
    row = await client.conversation.update(where={"id": conversation_id}, data={"title": title.strip() or "New conversation"})
    count = await client.message.count(where={"conversationId": conversation_id})
    return _to_summary(row, count)


def rename_conversation(conversation_id: str, title: str) -> Optional[dict[str, Any]]:
    return run_db(_rename(conversation_id, title))


async def _delete(conversation_id: str) -> bool:
    from app.db import _get_client

    client = await _get_client()
    row = await client.conversation.find_unique(where={"id": conversation_id})
    if row is None:
        return False
    await client.message.delete_many(where={"conversationId": conversation_id})
    await client.conversation.delete(where={"id": conversation_id})
    return True


def delete_conversation(conversation_id: str) -> bool:
    return run_db(_delete(conversation_id))


def build_context_for_conversation(conversation: dict[str, Any]) -> list[dict[str, Any]]:
    """Return only the last CONTEXT_WINDOW messages from this conversation."""
    recent_messages = conversation.get("messages", [])[-CONTEXT_WINDOW:]
    if recent_messages:
        context_items: list[dict[str, Any]] = []
        for msg in recent_messages:
            text = msg.get("transcript_text") or msg.get("input_text") or ""
            if not text:
                continue
            interp = msg.get("interpretation") or {}
            context_items.append({
                "text": text,
                "entities": interp.get("entities", []) if isinstance(interp, dict) else [],
                "interpretation": interp if isinstance(interp, dict) else {},
            })
        return context_items[-CONTEXT_WINDOW:]

    stored = conversation.get("context", {}).get("recent", []) if isinstance(conversation.get("context"), dict) else []
    fallback: list[dict[str, Any]] = []
    for item in stored[-CONTEXT_WINDOW:]:
        if isinstance(item, dict) and item.get("text"):
            fallback.append(item)
    return fallback[-CONTEXT_WINDOW:]


def _update_context_state(existing: dict[str, Any], text: str, interp: dict[str, Any], translation: dict[str, Any]) -> dict[str, Any]:
    entities = list(existing.get("entities") or [])
    locations = list(existing.get("locations") or [])
    for entity in interp.get("entities") or []:
        if entity not in entities:
            entities.append(entity)
    for ref in interp.get("resolved_references") or []:
        if " -> " in ref:
            target = ref.split(" -> ", 1)[1].split(" (", 1)[0].strip()
            if target and target not in locations and target not in entities:
                locations.append(target)
    recent = list(existing.get("recent") or [])
    recent.append({
        "text": text,
        "entities": interp.get("entities", []),
        "meaning_summary": interp.get("meaning_summary", ""),
        "gloss_sequence": translation.get("gloss_sequence", []),
    })
    return {
        "entities": entities[-20:],
        "locations": locations[-20:],
        "recent": recent[-CONTEXT_WINDOW:],
        "last_interpretation": interp,
        "last_gloss_sequence": translation.get("gloss_sequence", []),
    }


async def _append_message(
    conversation_id: str,
    *,
    input_text: Optional[str],
    transcript_text: Optional[str],
    audio_file_name: Optional[str],
    transcription: Optional[dict[str, Any]],
    interpretation: Optional[dict[str, Any]],
    translation: Optional[dict[str, Any]],
    title_if_new: Optional[str],
) -> dict[str, Any]:
    from app.db import _get_client

    client = await _get_client()
    row = await client.conversation.find_unique(where={"id": conversation_id})
    if row is None:
        raise KeyError(conversation_id)
    text = transcript_text or input_text or ""
    new_title = row.title
    msg_count = await client.message.count(where={"conversationId": conversation_id})
    if msg_count == 0 and text and (not row.title or row.title == "New conversation") and title_if_new:
        new_title = _title_from_text(title_if_new)

    state = _update_context_state(_as_dict(row.contextJson) or {}, text, interpretation or {}, translation or {})
    msg = await client.message.create(data={
        "conversationId": conversation_id,
        "role": "user",
        "inputText": input_text,
        "transcriptText": transcript_text,
        "audioFileName": audio_file_name,
        "transcriptionJson": Json(transcription) if transcription is not None else None,
        "interpretationJson": Json(interpretation) if interpretation is not None else None,
        "translationJson": Json(translation) if translation is not None else None,
    })
    await client.conversation.update(
        where={"id": conversation_id},
        data={"contextJson": Json(state), "title": new_title},
    )
    return _to_message(msg)


def append_message(
    conversation_id: str,
    *,
    input_text: Optional[str],
    transcript_text: Optional[str],
    audio_file_name: Optional[str],
    transcription: Optional[dict[str, Any]],
    interpretation: Optional[dict[str, Any]],
    translation: Optional[dict[str, Any]],
    title_if_new: Optional[str] = None,
) -> dict[str, Any]:
    return run_db(_append_message(
        conversation_id,
        input_text=input_text,
        transcript_text=transcript_text,
        audio_file_name=audio_file_name,
        transcription=transcription,
        interpretation=interpretation,
        translation=translation,
        title_if_new=title_if_new,
    ))
