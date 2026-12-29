"""Audio validation and temporary storage helpers."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
from uuid import uuid4

from fastapi import HTTPException, UploadFile


ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".mp4", ".aac"}
ALLOWED_CONTENT_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/webm",
    "video/webm",
    "audio/ogg",
    "audio/aac",
    "application/octet-stream",
}
MAX_AUDIO_BYTES = int(os.getenv("SYNC_MAX_AUDIO_BYTES", str(10 * 1024 * 1024)))


def validate_audio_upload(upload: UploadFile, data: bytes) -> str:
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded audio file is empty.")
    if len(data) > MAX_AUDIO_BYTES:
        max_mb = MAX_AUDIO_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"Audio file is too large. Maximum size is {max_mb:.0f} MB.",
        )

    name = (upload.filename or "audio").strip()
    suffix = Path(name).suffix.lower()
    content_type = (upload.content_type or "").lower().split(";")[0].strip()

    if suffix and suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio format '{suffix}'. Supported formats: {allowed}.",
        )
    if content_type and content_type not in ALLOWED_CONTENT_TYPES and not suffix:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio content type '{content_type}'.",
        )
    return suffix or ".bin"


def persist_upload_tmp(upload: UploadFile, data: bytes) -> Path:
    suffix = validate_audio_upload(upload, data)
    tmp_dir = Path(tempfile.gettempdir()) / "sync-audio"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    path = tmp_dir / f"{uuid4().hex}{suffix}"
    path.write_bytes(data)
    return path


def cleanup_tmp(path: Path | None) -> None:
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
