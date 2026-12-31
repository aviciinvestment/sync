from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware


def _load_env_file() -> None:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path)
        return
    except Exception:
        pass
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lstrip("\ufeff")
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")


_load_env_file()

from app.dataset import (
    DatasetError,
    InvalidRecordingError,
    RecordingNotFoundError,
    animation_payload,
    select_recording,
)
from app.schemas import (
    AnimationResponse,
    ContextInterpretationModel,
    GlossEntry,
    SignSummary,
    SignUnit,
    SpeechTranslationResponse,
    TranscriptionResponse,
    TranslationRequest,
    TranslationResponse,
)
from app.services.asr import ASRConfigurationError, ASRTranscriptionError, transcribe_audio
from app.services.audio import cleanup_tmp, persist_upload_tmp
from app.services import conversations as conv_store
from app.services.context import interpret_text
from app.services.nsl_translation import translate_to_sign_units
from app.sign_lookup import available_signs, normalise_text, resolve_sign


app = FastAPI(
    title="SYNC API",
    description="Nigerian Sign Language Translation System - recorded landmark animation prototype",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "SYNC API is running",
        "status": "healthy",
        "version": "0.3.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/speech/config")
def speech_config():
    provider = os.getenv("SYNC_ASR_PROVIDER", "none").strip().lower() or "none"
    key_present = bool(os.getenv("GROQ_API_KEY", "").strip()) if provider == "groq" else True
    configured = provider not in {"", "none", "disabled", "unconfigured"} and key_present
    model = None
    if provider == "groq":
        model = os.getenv("GROQ_ASR_MODEL", "whisper-large-v3-turbo").strip()
    elif provider in {"faster_whisper", "openai_whisper", "whisper", "http"}:
        model = os.getenv("SYNC_ASR_MODEL")
    return {
        "provider": provider,
        "configured": configured,
        "model": model,
        "language": os.getenv("SYNC_ASR_LANGUAGE", "en"),
    }


@app.get("/signs", response_model=list[SignSummary])
def list_signs():
    return available_signs()


@app.post("/translate", response_model=TranslationResponse)
def translate(request: TranslationRequest):
    normalized = normalise_text(request.text)
    if not normalized:
        raise HTTPException(status_code=422, detail="Please enter text to translate.")

    sign = resolve_sign(request.text)
    if sign is None:
        supported = [s["phrase"].upper() for s in available_signs() if s["supported"]]
        supported_text = ", ".join(supported) if supported else "none configured"
        raise HTTPException(
            status_code=404,
            detail=f"'{request.text.strip()}' is not a supported NSL phrase. Supported phrases: {supported_text}.",
        )
    if not sign["supported"]:
        raise HTTPException(
            status_code=404,
            detail=(
                f"'{sign['phrase']}' exists in the dataset but no recording meets the "
                "minimum technical tracking thresholds."
            ),
        )

    label = sign["label"]
    try:
        chosen, _candidates = select_recording(label)
    except (RecordingNotFoundError, InvalidRecordingError, DatasetError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if chosen is None:
        raise HTTPException(
            status_code=404,
            detail=f"No suitable recording found for '{sign['phrase']}'.",
        )

    animation_path = f"/signs/{label}/animation?recording_id={chosen.recording_id}"
    unit = SignUnit(
        phrase=sign["phrase"].upper(),
        animation_id=chosen.recording_id,
        duration=round(chosen.duration_ms / 1000.0, 3),
        label=label,
        sign_id=chosen.metadata.get("sign_id"),
        recording_id=chosen.recording_id,
        animation_endpoint=animation_path,
        quality_status=chosen.metadata.get("quality_status") or "unknown",
        linguistic_validation_status=chosen.linguistic_validation_status,
        message="Recorded landmark sequence; not an unrestricted English-to-NSL translation.",
        validation_status="technical_match_unvalidated" if chosen.linguistic_validation_status != "approved" else "linguistically_approved",
        provenance=f"dataset_recording:{chosen.metadata.get('sign_id') or label}",
    )
    return TranslationResponse(
        original_text=request.text,
        normalized_text=normalized,
        translated_text=sign["phrase"].upper(),
        sign_units=[unit],
        confidence=1.0,
        status="matched",
        message=(
            f"Matched '{sign['phrase'].upper()}' to recording {chosen.recording_id} "
            f"(technical quality: {chosen.metadata.get('quality_status') or 'unknown'}, "
            f"linguistic validation: {chosen.linguistic_validation_status})."
        ),
        gloss_sequence=[sign["phrase"].upper()],
        gloss_entries=[GlossEntry(
            gloss=sign["phrase"].upper(),
            source="recorded_dataset",
            validation_status=unit.validation_status or "technical_match_unvalidated",
            provenance=unit.provenance or "dataset_recording",
            supported=True,
            recording_id=chosen.recording_id,
            note=unit.message,
        )],
        unsupported_tokens=[],
        translation_note="Direct phrase-to-recorded-sign match; not validated NSL grammar or full sentence translation.",
    )


@app.get("/signs/{sign_key}/animation", response_model=AnimationResponse)
def get_animation(
    sign_key: str,
    recording_id: Optional[str] = Query(default=None),
):
    sign = resolve_sign(sign_key.replace("_", " "))
    if sign is None:
        raise HTTPException(status_code=404, detail=f"Unknown sign: '{sign_key}'.")

    label = sign["label"]
    try:
        chosen, candidates = select_recording(label, recording_id=recording_id)
    except RecordingNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRecordingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DatasetError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if chosen is None:
        raise HTTPException(
            status_code=404,
            detail=f"No suitable recording found for '{sign['phrase']}': no usable landmark arrays.",
        )

    return animation_payload(chosen, explicit=recording_id is not None, alternatives=candidates)


def _build_translation_response(text: str, previous_context: Optional[list[dict[str, Any]]] = None):
    interpretation = interpret_text(text, previous_context)
    resolution = translate_to_sign_units(interpretation)
    units = [SignUnit(**unit) for unit in resolution["sign_units"]]
    gloss_entries = [GlossEntry(**entry) for entry in resolution.get("gloss_entries", [])]
    translation = TranslationResponse(
        original_text=text,
        normalized_text=interpretation.normalized_text,
        translated_text=" ".join(resolution["gloss_sequence"]) if resolution["gloss_sequence"] else None,
        sign_units=units,
        confidence=interpretation.confidence,
        status=resolution["status"],
        message=resolution["message"],
        gloss_sequence=list(resolution.get("gloss_sequence", [])),
        gloss_entries=gloss_entries,
        unsupported_tokens=list(resolution.get("unsupported_tokens", [])),
        translation_note=resolution.get("translation_note"),
        context_resolution=resolution.get("context_resolution"),
    )
    return interpretation, translation


@app.post("/audio/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio_endpoint(
    file: UploadFile = File(...),
    language: Optional[str] = Query(default=None),
):
    data = await file.read()
    tmp_path = None
    try:
        tmp_path = persist_upload_tmp(file, data)
        result = transcribe_audio(tmp_path, language=language)
        return TranscriptionResponse(**result.to_dict())
    except ASRConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ASRTranscriptionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        cleanup_tmp(tmp_path)


@app.post("/speech/translate", response_model=SpeechTranslationResponse)
def speech_translate(request: TranslationRequest):
    normalized = normalise_text(request.text)
    if not normalized:
        raise HTTPException(status_code=422, detail="Please enter text to translate.")
    interpretation, translation = _build_translation_response(request.text)
    # Build transcription-shaped response for consistency (source is typed text).
    transcription = TranscriptionResponse(
        text=request.text,
        language=interpretation.detected_language,
        segments=[],
        provider="typed_text",
        model=None,
        duration_seconds=None,
        warnings=["No audio was transcribed; this response was generated from typed text."],
    )
    return SpeechTranslationResponse(
        transcription=transcription,
        interpretation=ContextInterpretationModel(**interpretation.model_dump()),
        translation=translation,
    )


@app.post("/voice-notes/translate", response_model=SpeechTranslationResponse)
async def voice_note_translate(
    file: UploadFile = File(...),
    language: Optional[str] = Query(default=None),
):
    data = await file.read()
    tmp_path = None
    try:
        tmp_path = persist_upload_tmp(file, data)
        transcript = transcribe_audio(tmp_path, language=language)
    except ASRConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ASRTranscriptionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        cleanup_tmp(tmp_path)

    interpretation, translation = _build_translation_response(transcript.text)
    return SpeechTranslationResponse(
        transcription=TranscriptionResponse(**transcript.to_dict()),
        interpretation=ContextInterpretationModel(**interpretation.model_dump()),
        translation=translation,
    )


@app.get("/conversations")
def list_conversations():
    return {"conversations": conv_store.list_conversations()}


@app.post("/conversations", status_code=201)
def create_conversation(request: dict[str, Any] = Body(default={})):
    return conv_store.create_conversation(request.get("title"))


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    detail = conv_store.get_conversation(conversation_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return detail


@app.patch("/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, request: dict[str, Any] = Body(...)):
    title = request.get("title")
    if not isinstance(title, str) or not title.strip():
        raise HTTPException(status_code=422, detail="A non-empty title is required.")
    detail = conv_store.rename_conversation(conversation_id, title)
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return detail


@app.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    if not conv_store.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True, "id": conversation_id}


@app.post("/conversations/{conversation_id}/messages")
async def post_conversation_message(
    conversation_id: str,
    text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    language: Optional[str] = Form(default=None),
):
    detail = conv_store.get_conversation(conversation_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if not (text and text.strip()) and file is None:
        raise HTTPException(status_code=422, detail="Provide text or an audio file.")

    previous_context = conv_store.build_context_for_conversation(detail)
    transcription: Optional[TranscriptionResponse] = None
    transcript_text: Optional[str] = None
    audio_file_name: Optional[str] = None
    tmp_path = None

    if file is not None:
        data = await file.read()
        try:
            tmp_path = persist_upload_tmp(file, data)
            result = transcribe_audio(tmp_path, language=language)
        except ASRConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ASRTranscriptionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        finally:
            cleanup_tmp(tmp_path)
        transcription = TranscriptionResponse(**result.to_dict())
        transcript_text = transcription.text
        audio_file_name = file.filename
        raw_text = transcript_text
    else:
        raw_text = (text or "").strip()
        transcription = TranscriptionResponse(
            text=raw_text,
            language="en",
            segments=[],
            provider="typed_text",
            warnings=["No audio was transcribed; this response was generated from typed text."],
        )

    interpretation, translation = _build_translation_response(raw_text, previous_context)
    saved = conv_store.append_message(
        conversation_id,
        input_text=(text or "").strip() or None,
        transcript_text=transcript_text,
        audio_file_name=audio_file_name,
        transcription=transcription.model_dump() if transcription else None,
        interpretation=interpretation.model_dump(),
        translation=translation.model_dump(),
        title_if_new=raw_text,
    )
    return {
        "conversation_id": conversation_id,
        "message": saved,
        "interpretation": ContextInterpretationModel(**interpretation.model_dump()),
        "translation": translation,
        "transcription": transcription,
    }
