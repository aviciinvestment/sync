"""Speech recognition abstraction.

Providers are selected via environment variables so the rest of the pipeline does
not depend on a single ASR engine.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import time
from typing import Any, Optional, Protocol


class ASRError(RuntimeError):
    pass


class ASRConfigurationError(ASRError):
    pass


class ASRTranscriptionError(ASRError):
    pass


@dataclass
class TranscriptSegment:
    start: Optional[float] = None
    end: Optional[float] = None
    text: str = ""
    confidence: Optional[float] = None


@dataclass
class TranscriptionResult:
    text: str
    language: Optional[str] = None
    segments: list[TranscriptSegment] = field(default_factory=list)
    provider: str = "none"
    model: Optional[str] = None
    duration_seconds: Optional[float] = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "language": self.language,
            "segments": [
                {
                    "start": s.start,
                    "end": s.end,
                    "text": s.text,
                    "confidence": s.confidence,
                }
                for s in self.segments
            ],
            "provider": self.provider,
            "model": self.model,
            "duration_seconds": self.duration_seconds,
            "warnings": self.warnings,
        }


class ASRProvider(Protocol):
    name: str

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        ...


class UnconfiguredASRProvider:
    name = "none"

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        raise ASRConfigurationError(
            "Speech recognition is not configured. Set SYNC_ASR_PROVIDER and the "
            "required provider settings (see .env.example). No audio was sent to an "
            "external service."
        )


class FasterWhisperProvider:
    name = "faster_whisper"

    def __init__(self) -> None:
        self.model_name = os.getenv("SYNC_ASR_MODEL", "small")
        self.device = os.getenv("SYNC_ASR_DEVICE", "cpu")
        self.compute_type = os.getenv("SYNC_ASR_COMPUTE_TYPE", "int8")

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        try:
            from faster_whisper import WhisperModel  # type: ignore
        except Exception as exc:  # pragma: no cover - optional dependency
            raise ASRConfigurationError(
                "SYNC_ASR_PROVIDER=faster_whisper but faster-whisper is not installed."
            ) from exc

        model = WhisperModel(self.model_name, device=self.device, compute_type=self.compute_type)
        lang = language or os.getenv("SYNC_ASR_LANGUAGE", "en") or None
        try:
            segments_iter, info = model.transcribe(str(audio_path), language=lang, vad_filter=True)
        except Exception as exc:
            raise ASRTranscriptionError(f"Audio transcription failed: {exc}") from exc

        segments: list[TranscriptSegment] = []
        parts: list[str] = []
        for seg in segments_iter:
            text = (getattr(seg, "text", "") or "").strip()
            if not text:
                continue
            segments.append(
                TranscriptSegment(
                    start=getattr(seg, "start", None),
                    end=getattr(seg, "end", None),
                    text=text,
                    confidence=None,
                )
            )
            parts.append(text)

        text = " ".join(parts).strip()
        if not text:
            raise ASRTranscriptionError("No speech was detected in the audio.")
        return TranscriptionResult(
            text=text,
            language=getattr(info, "language", lang),
            segments=segments,
            provider=self.name,
            model=self.model_name,
            duration_seconds=getattr(info, "duration", None),
            warnings=["Faster-Whisper accuracy depends on model size and audio quality; Nigerian English may require a tuned model/provider."],
        )


class OpenAIWhisperProvider:
    name = "openai_whisper"

    def __init__(self) -> None:
        self.model_name = os.getenv("SYNC_ASR_MODEL", "small")
        self.device = os.getenv("SYNC_ASR_DEVICE", "cpu")

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        try:
            import whisper  # type: ignore
        except Exception as exc:  # pragma: no cover - optional dependency
            raise ASRConfigurationError(
                "SYNC_ASR_PROVIDER=openai_whisper but openai-whisper is not installed."
            ) from exc

        lang = language or os.getenv("SYNC_ASR_LANGUAGE", "en") or None
        try:
            model = whisper.load_model(self.model_name, device=self.device)
            result = model.transcribe(str(audio_path), language=lang)
        except Exception as exc:
            raise ASRTranscriptionError(f"Audio transcription failed: {exc}") from exc

        text = (result.get("text") or "").strip()
        if not text:
            raise ASRTranscriptionError("No speech was detected in the audio.")
        segments = []
        for seg in result.get("segments") or []:
            seg_text = (seg.get("text") or "").strip()
            if not seg_text:
                continue
            segments.append(
                TranscriptSegment(
                    start=seg.get("start"),
                    end=seg.get("end"),
                    text=seg_text,
                    confidence=seg.get("avg_logprob"),
                )
            )
        return TranscriptionResult(
            text=text,
            language=result.get("language") or lang,
            segments=segments,
            provider=self.name,
            model=self.model_name,
            warnings=["Whisper accuracy depends on model size and audio quality; Nigerian English may require a tuned model/provider."],
        )


class GroqASRProvider:
    """Groq hosted Whisper transcription provider."""

    name = "groq"

    def __init__(self) -> None:
        self.api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.endpoint = os.getenv(
            "GROQ_ASR_URL", "https://api.groq.com/openai/v1/audio/transcriptions"
        ).strip()
        self.model_name = os.getenv("GROQ_ASR_MODEL", "whisper-large-v3-turbo").strip()
        self.timeout = float(os.getenv("GROQ_ASR_TIMEOUT", "60"))

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        if not self.api_key:
            raise ASRConfigurationError(
                "SYNC_ASR_PROVIDER=groq requires GROQ_API_KEY to be set in the backend environment."
            )

        try:
            import httpx
        except Exception as exc:  # pragma: no cover
            raise ASRConfigurationError("httpx is required for SYNC_ASR_PROVIDER=groq.") from exc

        lang = language or os.getenv("SYNC_ASR_LANGUAGE", "en") or None
        data: dict[str, Any] = {
            "model": self.model_name,
            "response_format": "verbose_json",
            "temperature": "0",
        }
        if lang:
            data["language"] = lang

        headers = {"Authorization": f"Bearer {self.api_key}"}
        started = time.perf_counter()
        try:
            with audio_path.open("rb") as fh:
                response = httpx.post(
                    self.endpoint,
                    headers=headers,
                    data=data,
                    files={"file": (audio_path.name, fh, "application/octet-stream")},
                    timeout=self.timeout,
                )
        except httpx.TimeoutException as exc:
            raise ASRTranscriptionError("Groq transcription request timed out.") from exc
        except httpx.HTTPError as exc:
            raise ASRTranscriptionError(f"Groq transcription request failed: {exc}") from exc
        elapsed = time.perf_counter() - started

        if response.status_code in {401, 403}:
            raise ASRConfigurationError("Groq API credentials are invalid or unauthorized.")
        if response.status_code == 429:
            raise ASRTranscriptionError("Groq rate limit reached. Please retry shortly.")
        if response.status_code >= 400:
            detail = ""
            try:
                payload = response.json()
                detail = str(
                    ((payload.get("error") or {}).get("message"))
                    or payload.get("message")
                    or payload
                )
            except Exception:
                detail = response.text[:200]
            raise ASRTranscriptionError(
                f"Groq transcription failed ({response.status_code}): {detail}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ASRTranscriptionError("Groq returned an invalid JSON response.") from exc

        text = str(payload.get("text") or "").strip()
        if not text:
            raise ASRTranscriptionError("No speech was detected in the audio.")

        segments: list[TranscriptSegment] = []
        for seg in payload.get("segments") or []:
            if not isinstance(seg, dict):
                continue
            seg_text = str(seg.get("text") or "").strip()
            if not seg_text:
                continue
            segments.append(
                TranscriptSegment(
                    start=seg.get("start"),
                    end=seg.get("end"),
                    text=seg_text,
                    confidence=seg.get("avg_logprob"),
                )
            )

        return TranscriptionResult(
            text=text,
            language=payload.get("language") or lang,
            segments=segments,
            provider=self.name,
            model=self.model_name,
            duration_seconds=payload.get("duration"),
            warnings=[
                f"Groq processing time: {elapsed:.2f}s (API round trip).",
                "Nigerian English accent accuracy has not been validated by automated tests; review transcripts before relying on them.",
            ],
        )


class HttpASRProvider:
    """Generic HTTP ASR adapter.

    This keeps the pipeline provider-agnostic. The configured endpoint is
    expected to accept multipart file field 'file' and return JSON containing
    at least a 'text' field.
    """

    name = "http"

    def __init__(self) -> None:
        self.url = os.getenv("SYNC_ASR_HTTP_URL", "").strip()
        self.api_key = os.getenv("SYNC_ASR_HTTP_API_KEY", "").strip()
        self.model_name = os.getenv("SYNC_ASR_MODEL")

    def transcribe(self, audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
        if not self.url:
            raise ASRConfigurationError("SYNC_ASR_PROVIDER=http requires SYNC_ASR_HTTP_URL.")

        try:
            import httpx
        except Exception as exc:  # pragma: no cover
            raise ASRConfigurationError("httpx is required for SYNC_ASR_PROVIDER=http.") from exc

        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = {}
        lang = language or os.getenv("SYNC_ASR_LANGUAGE")
        if lang:
            data["language"] = lang
        if self.model_name:
            data["model"] = self.model_name

        try:
            with audio_path.open("rb") as fh:
                response = httpx.post(
                    self.url,
                    headers=headers,
                    data=data,
                    files={"file": (audio_path.name, fh, "application/octet-stream")},
                    timeout=60.0,
                )
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            raise ASRTranscriptionError(f"HTTP ASR request failed: {exc}") from exc
        except ValueError as exc:
            raise ASRTranscriptionError("HTTP ASR response was not valid JSON.") from exc

        text = str(payload.get("text") or "").strip()
        if not text:
            raise ASRTranscriptionError("The ASR provider returned no transcript text.")
        segments = []
        for seg in payload.get("segments") or []:
            if not isinstance(seg, dict):
                continue
            seg_text = str(seg.get("text") or "").strip()
            if not seg_text:
                continue
            segments.append(
                TranscriptSegment(
                    start=seg.get("start"),
                    end=seg.get("end"),
                    text=seg_text,
                    confidence=seg.get("confidence"),
                )
            )
        return TranscriptionResult(
            text=text,
            language=payload.get("language") or lang,
            segments=segments,
            provider=self.name,
            model=self.model_name,
            warnings=list(payload.get("warnings") or []),
        )


def get_asr_provider() -> ASRProvider:
    provider = os.getenv("SYNC_ASR_PROVIDER", "none").strip().lower()
    if provider in {"", "none", "disabled", "unconfigured"}:
        return UnconfiguredASRProvider()
    if provider == "groq":
        return GroqASRProvider()
    if provider == "faster_whisper":
        return FasterWhisperProvider()
    if provider in {"openai_whisper", "whisper"}:
        return OpenAIWhisperProvider()
    if provider == "http":
        return HttpASRProvider()
    raise ASRConfigurationError(
        f"Unknown SYNC_ASR_PROVIDER '{provider}'. Supported: none, groq, faster_whisper, openai_whisper, http."
    )


def transcribe_audio(audio_path: Path, *, language: Optional[str] = None) -> TranscriptionResult:
    provider = get_asr_provider()
    return provider.transcribe(audio_path, language=language)
