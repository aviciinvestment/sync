"""Prisma ORM (PostgreSQL) access layer with graceful file fallback."""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_root_env() -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path)
        return
    except Exception:
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key and key not in os.environ:
                os.environ[key] = value.strip().strip('"').strip("'")


def configure_prisma_env() -> None:
    os.environ.setdefault("PRISMA_USE_NODEJS_BIN", "false")
    cache_dir = Path.home() / ".cache" / "prisma-python"
    qe = cache_dir / "query-engine-windows.exe"
    if qe.exists():
        os.environ.setdefault("PRISMA_QUERY_ENGINE_BINARY", str(qe))
    eng_dir = cache_dir / "binaries" / "5.17.0" / "393aa359c9ad4a4bb28630fb5613f9c281cde053" / "node_modules" / "@prisma" / "engines"
    se = eng_dir / "schema-engine-windows.exe"
    if se.exists():
        os.environ.setdefault("PRISMA_SCHEMA_ENGINE_BINARY", str(se))
    npm_prisma = cache_dir / "binaries" / "5.17.0" / "393aa359c9ad4a4bb28630fb5613f9c281cde053" / "node_modules" / "prisma" / "build" / "index.js"
    if npm_prisma.exists():
        os.environ.setdefault("PRISMA_CLI_ENTRYPOINT", str(npm_prisma))


load_root_env()
configure_prisma_env()

_loop: Optional[asyncio.AbstractEventLoop] = None
_client: Any = None
_lock = threading.Lock()


def _ensure_loop() -> asyncio.AbstractEventLoop:
    global _loop
    with _lock:
        if _loop is not None and _loop.is_running():
            return _loop

        ready = threading.Event()

        def runner() -> None:
            global _loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            _loop = loop
            ready.set()
            loop.run_forever()

        thread = threading.Thread(target=runner, name="prisma-loop", daemon=True)
        thread.start()
        ready.wait(timeout=10)
        assert _loop is not None
        return _loop


def run_db(coro: Any, timeout: float = 30.0) -> Any:
    loop = _ensure_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=timeout)


async def _get_client() -> Any:
    global _client
    from prisma import Prisma

    if _client is None:
        _client = Prisma()
    if not _client.is_connected():
        await _client.connect()
    return _client


def get_client() -> Any:
    return run_db(_get_client())


async def _fetch_metadata() -> list[dict[str, Any]]:
    client = await _get_client()
    rows = await client.recording.find_many(order=[{"recordedAt": "asc"}, {"repetition": "asc"}])
    records: list[dict[str, Any]] = []
    for row in rows:
        raw = row.rawMetadata
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                continue
        if isinstance(raw, dict) and raw.get("file_path"):
            records.append(dict(raw))
    return records


def _as_python(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


async def _fetch_dictionary() -> Optional[dict[str, Any]]:
    client = await _get_client()
    dictionaries = await client.dictionary.find_many(order={"id": "asc"})
    if not dictionaries:
        return None
    dictionary = dictionaries[0]
    signs = await client.sign.find_many(
        where={"inDictionary": True},
        order={"id": "asc"},
    )
    entries: list[dict[str, Any]] = []
    for sign in signs:
        sign.dictionaryRaw = _as_python(sign.dictionaryRaw)
        if isinstance(sign.dictionaryRaw, dict):
            entries.append(dict(sign.dictionaryRaw))
        else:
            entries.append(
                {
                    "sign_id": sign.signId,
                    "gloss": sign.gloss,
                    "category": sign.category,
                    "english_meanings": list(sign.englishMeanings or []),
                    "description": sign.description or "",
                    "hand_configuration": _as_python(sign.handConfiguration),
                    "linguistic_information": _as_python(sign.linguisticInformation),
                    "regional_variants": _as_python(sign.regionalVariants),
                    "linguistic_review": {
                        "status": sign.reviewStatus,
                        "reviewer_id": sign.reviewerId,
                        "review_date": sign.reviewDate,
                        "notes": sign.reviewNotes or "",
                    },
                }
            )
    return {
        "dictionary_version": dictionary.version,
        "language": dictionary.language,
        "language_code": dictionary.languageCode,
        "signs": entries,
    }


def _reconstruct_npz(row: Any) -> dict[str, Any]:
    import numpy as np

    lm = row.landmarks
    arrays: dict[str, Any] = {
        "hands": np.array(_as_python(lm.hands), dtype=np.float32),
        "face": np.array(_as_python(lm.face), dtype=np.float32),
        "blendshapes": np.array(_as_python(lm.blendshapes), dtype=np.float32),
        "pose": np.array(_as_python(lm.pose), dtype=np.float32),
        "timestamps": np.array(_as_python(lm.timestamps), dtype=np.int64),
    }
    for field_name, np_key, dtype in (
        ("rawHandCounts", "raw_hand_counts", np.int32),
        ("handednessLabels", "handedness_labels", None),
        ("ambiguousFrames", "ambiguous_frames", bool),
        ("assignmentMethods", "assignment_methods", None),
    ):
        raw_val = _as_python(getattr(lm, field_name, None))
        if raw_val is not None:
            arrays[np_key] = np.array(raw_val, dtype=dtype) if dtype is not None else np.array(raw_val)

    npz_meta = _as_python(row.npzMetadata)
    npz_meta = npz_meta if isinstance(npz_meta, dict) else {}
    for key, value in npz_meta.items():
        if key not in arrays:
            arrays[key] = np.array(value)
    return arrays


async def _fetch_npz_arrays(relative_path: str) -> Optional[dict[str, Any]]:
    client = await _get_client()
    row = await client.recording.find_first(
        where={"filePath": relative_path},
        include={"landmarks": True},
    )
    if row is None or row.landmarks is None:
        return None
    return _reconstruct_npz(row)


async def _ping() -> bool:
    client = await _get_client()
    await client.recording.count()
    return True


_avail_cache: tuple[float, bool] | None = None


def is_database_available() -> bool:
    global _avail_cache
    if not os.getenv("DATABASE_URL"):
        return False
    now = time.monotonic()
    if _avail_cache is not None:
        expires, cached_val = _avail_cache
        if now < expires:
            return cached_val
    try:
        ok = bool(run_db(_ping(), timeout=30.0))
        _avail_cache = (now + 10.0, ok)
        return ok
    except Exception:
        _avail_cache = (now + 30.0, False)
        return False


def load_metadata_from_db() -> list[dict[str, Any]]:
    return run_db(_fetch_metadata())


def load_dictionary_from_db() -> Optional[dict[str, Any]]:
    return run_db(_fetch_dictionary())


def load_npz_from_db(data_dir: Path, file_path: Path) -> Optional[dict[str, Any]]:
    resolved = file_path.resolve()
    root = data_dir.resolve()
    if not resolved.is_relative_to(root):
        return None
    relative_path = resolved.relative_to(root).as_posix()
    return run_db(_fetch_npz_arrays(relative_path))
