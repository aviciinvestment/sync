from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.dataset import (
    DatasetError,
    InvalidRecordingError,
    RecordingNotFoundError,
    animation_payload,
    select_recording,
)
from app.schemas import (
    AnimationResponse,
    SignSummary,
    SignUnit,
    TranslationRequest,
    TranslationResponse,
)
from app.sign_lookup import available_signs, normalise_text, resolve_sign


app = FastAPI(
    title="SYNC API",
    description="Nigerian Sign Language Translation System — recorded landmark animation prototype",
    version="0.2.0",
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
        "version": "0.2.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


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
        raise HTTPException(
            status_code=404,
            detail=f"'{request.text.strip()}' is not a supported NSL phrase. Supported phrases: HELLO, GOOD MORNING.",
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
        chosen, candidates = select_recording(label)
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
