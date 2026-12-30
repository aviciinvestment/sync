from dataclasses import dataclass, field
import json
from pathlib import Path
import time
from typing import Any, Optional

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
METADATA_FILE = DATA_DIR / "metadata" / "recordings.jsonl"
DICTIONARY_FILE = DATA_DIR / "metadata" / "sign_dictionary.json"

EXPECTED_SHAPES = {
    "hands": (2, 21, 3),
    "face": (478, 3),
    "blendshapes": (52,),
    "pose": (33, 4),
}

MIN_HAND_UNION_COVERAGE = 0.70
MIN_FACE_COVERAGE = 0.40
MIN_POSE_COVERAGE = 0.70


class DatasetError(Exception):
    pass


class RecordingNotFoundError(DatasetError):
    pass


class InvalidRecordingError(DatasetError):
    pass


@dataclass
class RecordingCandidate:
    metadata: dict[str, Any]
    file_path: Path
    frame_count: int
    duration_ms: float
    usable: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    right_coverage: float = 0.0
    left_coverage: float = 0.0
    hand_union_coverage: float = 0.0
    both_hands_coverage: float = 0.0
    face_coverage: float = 0.0
    pose_coverage: float = 0.0
    ambiguous_frame_rate: float = 0.0
    quality_score: float = 0.0
    linguistic_validation_status: str = "unreviewed"

    @property
    def recording_id(self) -> str:
        return str(self.metadata.get("recording_id") or self.file_path.stem)

    @property
    def label(self) -> str:
        return str(self.metadata.get("label") or self.file_path.parent.name)

    def summary(self) -> dict[str, Any]:
        return {
            "recording_id": self.recording_id,
            "file_path": self.metadata.get("file_path"),
            "frames": self.frame_count,
            "duration_ms": round(self.duration_ms, 1),
            "quality_status": self.metadata.get("quality_status") or "unknown",
            "linguistic_validation_status": self.linguistic_validation_status,
            "sign_id": self.metadata.get("sign_id"),
            "usable": self.usable,
            "quality_score": round(self.quality_score, 3),
            "hand_union_coverage": round(self.hand_union_coverage, 3),
            "right_hand_coverage": round(self.right_coverage, 3),
            "left_hand_coverage": round(self.left_coverage, 3),
            "both_hands_coverage": round(self.both_hands_coverage, 3),
            "face_coverage": round(self.face_coverage, 3),
            "pose_coverage": round(self.pose_coverage, 3),
            "ambiguous_frame_rate": round(self.ambiguous_frame_rate, 3),
            "issues": list(self.issues),
            "warnings": list(self.warnings),
        }


_CACHE_TTL_SECONDS = 5.0
_CACHE: dict[str, tuple[float, Any]] = {}


def _cache_get(key: str) -> Optional[Any]:
    item = _CACHE.get(key)
    if item is None:
        return None
    expires, value = item
    if time.monotonic() >= expires:
        _CACHE.pop(key, None)
        return None
    return value


def _cache_set(key: str, value: Any) -> None:
    _CACHE[key] = (time.monotonic() + _CACHE_TTL_SECONDS, value)


def load_metadata() -> list[dict[str, Any]]:
    cached = _cache_get("metadata")
    if cached is not None:
        return [dict(r) for r in cached]

    try:
        from app.db import is_database_available, load_metadata_from_db

        if is_database_available():
            db_records = load_metadata_from_db()
            if db_records:
                _cache_set("metadata", db_records)
                return [dict(r) for r in db_records]
    except Exception:
        pass

    if not METADATA_FILE.exists():
        raise DatasetError(f"Metadata file not found: {METADATA_FILE}")

    records: list[dict[str, Any]] = []
    with METADATA_FILE.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and record.get("file_path"):
                records.append(record)
    _cache_set("metadata", records)
    return [dict(r) for r in records]


def load_dictionary() -> dict[str, Any]:
    cached = _cache_get("dictionary")
    if cached is not None:
        return cached

    try:
        from app.db import is_database_available, load_dictionary_from_db

        if is_database_available():
            db_dict = load_dictionary_from_db()
            if isinstance(db_dict, dict) and "signs" in db_dict:
                _cache_set("dictionary", db_dict)
                return db_dict
    except Exception:
        pass

    if not DICTIONARY_FILE.exists():
        return {"signs": []}
    with DICTIONARY_FILE.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    result = data if isinstance(data, dict) else {"signs": []}
    _cache_set("dictionary", result)
    return result


def dictionary_lookups() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    dictionary = load_dictionary()
    by_sign_id: dict[str, dict[str, Any]] = {}
    by_alias: dict[str, dict[str, Any]] = {}
    for entry in dictionary.get("signs", []):
        if not isinstance(entry, dict):
            continue
        sign_id = entry.get("sign_id")
        gloss = entry.get("gloss")
        if sign_id:
            by_sign_id[str(sign_id)] = entry
        aliases = [gloss] + list(entry.get("english_meanings") or [])
        for alias in aliases:
            if alias:
                by_alias[str(alias).strip().lower()] = entry
    return by_sign_id, by_alias


def _resolve_recording_path(file_path: str) -> Path:
    root = DATA_DIR.resolve()
    candidate = (DATA_DIR / file_path).resolve()
    if not candidate.is_relative_to(root):
        raise InvalidRecordingError(f"Recording path escapes data directory: {file_path}")
    return candidate


def _nonzero_mask(array: np.ndarray) -> np.ndarray:
    if array.ndim == 3:
        return np.any(array != 0, axis=tuple(range(1, array.ndim)))
    return np.any(array != 0, axis=1)


def load_npz(file_path: Path) -> dict[str, np.ndarray]:
    cache_key = f"npz:{file_path.resolve()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return {k: v.copy() for k, v in cached.items()}

    try:
        from app.db import is_database_available, load_npz_from_db

        if is_database_available():
            db_arrays = load_npz_from_db(DATA_DIR, file_path)
            if db_arrays is not None:
                _cache_set(cache_key, db_arrays)
                return {k: v.copy() for k, v in db_arrays.items()}
    except Exception:
        pass

    try:
        with np.load(file_path, allow_pickle=False) as archive:
            arrays = {key: archive[key].copy() for key in archive.files}
            _cache_set(cache_key, arrays)
            return arrays
    except (OSError, ValueError, KeyError) as exc:
        raise InvalidRecordingError(f"Could not read recording {file_path}: {exc}") from exc


def evaluate_recording(
    metadata: dict[str, Any], arrays: dict[str, np.ndarray], file_path: Path
) -> RecordingCandidate:
    issues: list[str] = []
    warnings: list[str] = []

    frame_counts: dict[str, int] = {}
    for key, expected_shape in EXPECTED_SHAPES.items():
        if key not in arrays:
            issues.append(f"Missing array: {key}")
            continue
        array = arrays[key]
        if array.ndim != len(expected_shape) + 1 or array.shape[1:] != expected_shape:
            issues.append(f"Unexpected shape for {key}: {array.shape}")
            continue
        if not np.isfinite(array).all():
            warnings.append(f"Non-finite values in {key} treated as missing")
        frame_counts[key] = int(array.shape[0])

    if "timestamps" not in arrays:
        issues.append("Missing timestamps")
        timestamps = None
    else:
        timestamps = arrays["timestamps"]
        if timestamps.ndim != 1 or len(timestamps) == 0:
            issues.append("Timestamps must be a non-empty 1D array")
            timestamps = None
        elif not np.isfinite(timestamps).all() or not np.all(np.diff(timestamps) > 0):
            issues.append("Timestamps are not strictly increasing")
            timestamps = None
        else:
            frame_counts["timestamps"] = len(timestamps)

    if len(set(frame_counts.values())) > 1:
        issues.append(f"Frame count mismatch: {frame_counts}")
    frame_count = next(iter(frame_counts.values()), 0)

    metadata_frames = metadata.get("frames")
    if metadata_frames is not None and frame_count and int(metadata_frames) != frame_count:
        warnings.append(
            f"Metadata reports {metadata_frames} frames, NPZ contains {frame_count}"
        )

    right_coverage = left_coverage = hand_union = both_hands = 0.0
    face_coverage = pose_coverage = ambiguous_rate = 0.0

    if "hands" in arrays and arrays["hands"].shape[1:] == EXPECTED_SHAPES["hands"]:
        hands = np.nan_to_num(arrays["hands"], nan=0.0, posinf=0.0, neginf=0.0)
        right_mask = _nonzero_mask(hands[:, 0])
        left_mask = _nonzero_mask(hands[:, 1])
        right_coverage = float(np.mean(right_mask)) if len(right_mask) else 0.0
        left_coverage = float(np.mean(left_mask)) if len(left_mask) else 0.0
        hand_union = float(np.mean(right_mask | left_mask)) if len(right_mask) else 0.0
        both_hands = float(np.mean(right_mask & left_mask)) if len(right_mask) else 0.0

    if "face" in arrays and arrays["face"].shape[1:] == EXPECTED_SHAPES["face"]:
        face = np.nan_to_num(arrays["face"], nan=0.0, posinf=0.0, neginf=0.0)
        face_coverage = float(np.mean(_nonzero_mask(face)))

    if "pose" in arrays and arrays["pose"].shape[1:] == EXPECTED_SHAPES["pose"]:
        pose = np.nan_to_num(arrays["pose"], nan=0.0, posinf=0.0, neginf=0.0)
        pose_visible = np.any(pose[:, :, :3] != 0, axis=2) & (pose[:, :, 3] >= 0.5)
        pose_coverage = float(np.mean(np.any(pose_visible, axis=1)))

    metadata_ambiguous = metadata.get("ambiguous_frame_rate")
    if metadata_ambiguous is not None:
        ambiguous_rate = float(metadata_ambiguous)

    if not issues:
        if hand_union < MIN_HAND_UNION_COVERAGE:
            issues.append(
                f"Insufficient hand tracking ({hand_union * 100:.0f}% of frames)"
            )
        if face_coverage < MIN_FACE_COVERAGE:
            issues.append(
                f"Insufficient face tracking ({face_coverage * 100:.0f}% of frames)"
            )
        if pose_coverage < MIN_POSE_COVERAGE:
            issues.append(
                f"Insufficient pose tracking ({pose_coverage * 100:.0f}% of frames)"
            )

    if ambiguous_rate > 0.15:
        warnings.append(f"Ambiguous handedness in {ambiguous_rate * 100:.0f}% of frames")

    duration_ms = (
        float(timestamps[-1] - timestamps[0])
        if timestamps is not None and len(timestamps) > 1
        else 0.0
    )

    score = (
        0.35 * hand_union
        + 0.20 * both_hands
        + 0.15 * face_coverage
        + 0.15 * pose_coverage
        + 0.10 * (1.0 - ambiguous_rate)
        + 0.05 * min(frame_count / 60.0, 1.0)
    )
    if metadata.get("quality_status") == "approved":
        score += 0.25
    if metadata.get("sign_id"):
        score += 0.05

    sign_id = metadata.get("sign_id")
    by_sign_id, _ = dictionary_lookups()
    dictionary_entry = by_sign_id.get(str(sign_id)) if sign_id else None
    review_status = (
        (dictionary_entry or {}).get("linguistic_review") or {}
    ).get("status")
    if metadata.get("quality_status") == "approved" and review_status == "approved":
        linguistic_status = "approved"
    elif review_status == "approved":
        linguistic_status = "dictionary_approved_recording_pending"
    else:
        linguistic_status = "unreviewed"

    return RecordingCandidate(
        metadata=metadata,
        file_path=file_path,
        frame_count=frame_count,
        duration_ms=duration_ms,
        usable=not issues,
        issues=issues,
        warnings=warnings,
        right_coverage=right_coverage,
        left_coverage=left_coverage,
        hand_union_coverage=hand_union,
        both_hands_coverage=both_hands,
        face_coverage=face_coverage,
        pose_coverage=pose_coverage,
        ambiguous_frame_rate=ambiguous_rate,
        quality_score=score,
        linguistic_validation_status=linguistic_status,
    )


def load_candidates(label: Optional[str] = None) -> list[RecordingCandidate]:
    candidates: list[RecordingCandidate] = []
    target = label.strip().upper().replace(" ", "_") if label else None
    for metadata in load_metadata():
        record_label = str(metadata.get("label") or "").strip().upper().replace(" ", "_")
        if target and record_label != target:
            continue
        try:
            path = _resolve_recording_path(str(metadata["file_path"]))
        except InvalidRecordingError:
            continue
        try:
            arrays = load_npz(path)
        except InvalidRecordingError as exc:
            if not path.exists():
                continue
            candidate = RecordingCandidate(
                metadata=metadata,
                file_path=path,
                frame_count=0,
                duration_ms=0.0,
                usable=False,
                issues=[str(exc)],
            )
        else:
            candidate = evaluate_recording(metadata, arrays, path)
        candidates.append(candidate)

    candidates.sort(
        key=lambda c: (c.usable, c.quality_score, c.frame_count),
        reverse=True,
    )
    return candidates


def select_recording(
    label: str, recording_id: Optional[str] = None
) -> tuple[Optional[RecordingCandidate], list[RecordingCandidate]]:
    candidates = load_candidates(label)
    if recording_id:
        chosen = next((c for c in candidates if c.recording_id == recording_id), None)
        if chosen is None:
            raise RecordingNotFoundError(
                f"Recording '{recording_id}' not found for '{label}'."
            )
        if not chosen.usable:
            raise InvalidRecordingError(
                f"Recording '{recording_id}' is not usable: {'; '.join(chosen.issues)}"
            )
        return chosen, candidates
    for candidate in candidates:
        if candidate.usable:
            return candidate, candidates
    return None, candidates


def animation_payload(
    candidate: RecordingCandidate,
    explicit: bool = False,
    alternatives: Optional[list[RecordingCandidate]] = None,
) -> dict[str, Any]:
    arrays = load_npz(candidate.file_path)
    for key in EXPECTED_SHAPES:
        if key not in arrays:
            raise InvalidRecordingError(f"Recording missing {key}: {candidate.file_path}")
    try:
        timestamps = arrays["timestamps"]
        relative = (timestamps - timestamps[0]).astype(np.int64)
    except (KeyError, ValueError, IndexError) as exc:
        raise InvalidRecordingError(f"Invalid timestamps: {exc}") from exc

    def clean(array: np.ndarray, decimals: int) -> list[Any]:
        safe = np.nan_to_num(array, nan=0.0, posinf=0.0, neginf=0.0)
        return np.round(safe, decimals).tolist()

    return {
        "label": candidate.label,
        "sign_id": candidate.metadata.get("sign_id"),
        "recording_id": candidate.recording_id,
        "frame_count": candidate.frame_count,
        "timestamps": relative.tolist(),
        "duration_ms": round(float(relative[-1] - relative[0]), 1) if len(relative) > 1 else 0.0,
        "hands": clean(arrays["hands"], 4),
        "face": clean(arrays["face"], 4),
        "blendshapes": clean(arrays["blendshapes"], 3),
        "pose": clean(arrays["pose"], 4),
        "recording_info": {
            **candidate.summary(),
            "signer_id": candidate.metadata.get("signer_id"),
            "category": candidate.metadata.get("category"),
            "repetition": candidate.metadata.get("repetition"),
            "recording_type": candidate.metadata.get("recording_type"),
            "recorded_at": candidate.metadata.get("recorded_at"),
            "recording_fps": candidate.metadata.get("recording_fps"),
            "right_detection_rate": candidate.metadata.get("right_detection_rate"),
            "left_detection_rate": candidate.metadata.get("left_detection_rate"),
            "face_detection_rate": candidate.metadata.get("face_detection_rate"),
            "pose_detection_rate": candidate.metadata.get("pose_detection_rate"),
            "selection_reason": (
                "Explicit recording selected"
                if explicit
                else "Highest technical quality score among usable recordings"
            ),
            "available_recordings": [
                {
                    "recording_id": other.recording_id,
                    "usable": other.usable,
                    "quality_score": round(other.quality_score, 3),
                    "quality_status": other.metadata.get("quality_status") or "unknown",
                    "issues": list(other.issues),
                }
                for other in (alternatives if alternatives is not None else [candidate])
            ],
        },
    }
