from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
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
    SignSummary,
    SignUnit,
    SpeechTranslationResponse,
    TranscriptionResponse,
    TranslationRequest,
    TranslationResponse,
)
from app.services.asr import ASRConfigurationError, ASRTranscriptionError, transcribe_audio
from app.services.audio import cleanup_tmp, persist_upload_tmp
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
    allow_methods=["GET", "POST"],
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
    return TranslationResponse(
        original_text=request.text,
        normalized_text=normalized,
        translated_text=sign["phrase"].upper(),
        sign_units=[
            SignUnit(
                phrase=sign["phrase"].upper(),
                animation_id=chosen.recording_id,
                duration=round(chosen.duration_ms / 1000.0, 3),
                label=label,
                sign_id=chosen.metadata.get("sign_id"),
                recording_id=chosen.recording_id,
                animation_endpoint=animation_path,
                quality_status=chosen.metadata.get("quality_status") or "unknown",
                linguistic_validation_status=chosen.linguistic_validation_status,
                message=(
                    "Recorded landmark sequence; not an unrestricted English-to-NSL translation."
                ),
            )
        ],
        confidence=1.0,
        status="matched",
        message=(
            f"Matched '{sign['phrase'].upper()}' to recording {chosen.recording_id} "
            f"(technical quality: {chosen.metadata.get('quality_status') or 'unknown'}, "
            f"linguistic validation: {chosen.linguistic_validation_status})."
        ),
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


def _build_translation_response(text: str) -> TranslationResponse:
    interpretation = interpret_text(text)
    resolution = translate_to_sign_units(interpretation)
    units = [SignUnit(**unit) for unit in resolution["sign_units"]]
    return TranslationResponse(
        original_text=text,
        normalized_text=interpretation.normalized_text,
        translated_text=" ".join(resolution["gloss_sequence"]) if resolution["gloss_sequence"] else None,
        sign_units=units,
        confidence=interpretation.confidence,
        status=resolution["status"],
        message=resolution["message"],
    )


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
    interpretation = interpret_text(request.text)
    resolution = translate_to_sign_units(interpretation)
    translation = TranslationResponse(
        original_text=request.text,
        normalized_text=interpretation.normalized_text,
        translated_text=" ".join(resolution["gloss_sequence"]) if resolution["gloss_sequence"] else None,
        sign_units=[SignUnit(**unit) for unit in resolution["sign_units"]],
        confidence=interpretation.confidence,
        status=resolution["status"],
        message=resolution["message"],
    )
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

    interpretation = interpret_text(transcript.text)
    resolution = translate_to_sign_units(interpretation)
    translation = TranslationResponse(
        original_text=transcript.text,
        normalized_text=interpretation.normalized_text,
        translated_text=" ".join(resolution["gloss_sequence"]) if resolution["gloss_sequence"] else None,
        sign_units=[SignUnit(**unit) for unit in resolution["sign_units"]],
        confidence=interpretation.confidence,
        status=resolution["status"],
        message=resolution["message"],
    )
    return SpeechTranslationResponse(
        transcription=TranscriptionResponse(**transcript.to_dict()),
        interpretation=ContextInterpretationModel(**interpretation.model_dump()),
        translation=translation,
    )
