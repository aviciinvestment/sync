"""Seed PostgreSQL via Prisma ORM from SYNC dataset and ASR evaluation files."""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.db import configure_prisma_env, load_root_env  # noqa: E402

load_root_env()
configure_prisma_env()

import numpy as np  # noqa: E402
from prisma import Json, Prisma  # noqa: E402

from app.dataset import (  # noqa: E402
    DATA_DIR,
    DICTIONARY_FILE,
    METADATA_FILE,
    evaluate_recording,
    load_npz,
)
from app.sign_lookup import label_to_phrase, normalise_text  # noqa: E402

ASR_DIR = PROJECT_ROOT / "docs" / "asr_evaluation"


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


async def seed_dictionary_and_signs(db: Prisma) -> tuple[dict[str, int], int]:
    raw_text = DICTIONARY_FILE.read_text(encoding="utf-8-sig").strip() if DICTIONARY_FILE.exists() else "{}"
    dictionary_data = json.loads(raw_text) if raw_text else {}
    if not isinstance(dictionary_data, dict):
        dictionary_data = {}

    dict_row = await db.dictionary.upsert(
        where={"version": str(dictionary_data.get("dictionary_version") or "1.0")},
        data={
            "create": {
                "version": str(dictionary_data.get("dictionary_version") or "1.0"),
                "language": str(dictionary_data.get("language") or "Nigerian Sign Language"),
                "languageCode": str(dictionary_data.get("language_code") or "nsl"),
                "sourceFile": str(DICTIONARY_FILE.relative_to(PROJECT_ROOT).as_posix()),
            },
            "update": {
                "language": str(dictionary_data.get("language") or "Nigerian Sign Language"),
                "languageCode": str(dictionary_data.get("language_code") or "nsl"),
            },
        },
    )

    metadata_records = []
    with METADATA_FILE.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                record = json.loads(line)
                if isinstance(record, dict) and record.get("file_path"):
                    metadata_records.append(record)

    labels: dict[str, dict[str, Any]] = {}
    for rec in metadata_records:
        label = str(rec.get("label") or "").strip().upper().replace(" ", "_")
        labels.setdefault(label, rec)

    entries_by_label: dict[str, dict[str, Any]] = {}
    for entry in dictionary_data.get("signs", []):
        if not isinstance(entry, dict):
            continue
        gloss = str(entry.get("gloss") or "").strip().upper()
        label = gloss.replace(" ", "_")
        entries_by_label[label] = entry
        labels.setdefault(label, {})

    for label, first_rec in labels.items():
        entry = entries_by_label.get(label)
        phrase = label_to_phrase(label)
        gloss = str(entry.get("gloss")) if entry and entry.get("gloss") else label
        english_meanings = [str(m) for m in (entry.get("english_meanings") or [])] if entry else [phrase]
        if phrase not in english_meanings:
            english_meanings.append(phrase)

        review = (entry or {}).get("linguistic_review") or {}
        signer_ids = [str(s) for s in ((entry or {}).get("signer_ids") or []) if s]
        if first_rec.get("signer_id"):
            for sid in [str(first_rec["signer_id"])]:
                if sid not in signer_ids:
                    signer_ids.append(sid)

        for sid in signer_ids:
            await db.signer.upsert(
                where={"signerId": sid},
                data={"create": {"signerId": sid}, "update": {}},
            )

        sign_data = {
            "phrase": phrase,
            "gloss": gloss,
            "signId": (entry or {}).get("sign_id") or None,
            "category": (entry or {}).get("category") or first_rec.get("category"),
            "language": str(dictionary_data.get("language") or "Nigerian Sign Language"),
            "description": (entry or {}).get("description"),
            "englishMeanings": english_meanings,
            "regionalVariants": Json((entry or {}).get("regional_variants") or []),
            "reviewStatus": str(review.get("status") or "pending"),
            "reviewerId": review.get("reviewer_id"),
            "reviewDate": str(review.get("review_date")) if review.get("review_date") else None,
            "reviewNotes": review.get("notes") or "",
            "inDictionary": entry is not None,
            "dictionaryId": dict_row.id if entry is not None else None,
            "signers": {"connect": [{"signerId": sid} for sid in signer_ids]},
        }
        if entry is not None:
            sign_data["handConfiguration"] = Json(entry.get("hand_configuration"))
            sign_data["linguisticInformation"] = Json(entry.get("linguistic_information"))
            sign_data["dictionaryRaw"] = Json(entry)
        await db.sign.upsert(
            where={"label": label},
            data={"create": {"label": label, **sign_data}, "update": sign_data},
        )

    return {label: label for label in labels}, len(dictionary_data.get("signs", []))


async def seed_recordings(db: Prisma) -> int:
    by_sign_id, by_alias = {}, {}
    dict_rows = await db.sign.find_many(where={"inDictionary": True})
    for row in dict_rows:
        if row.signId:
            by_sign_id[row.signId] = row.dictionaryRaw or {}
        for alias in row.englishMeanings or []:
            by_alias[alias.strip().lower()] = row.dictionaryRaw or {}

    signer_ids: set[str] = set()
    records: list[dict[str, Any]] = []
    with METADATA_FILE.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if not isinstance(rec, dict) or not rec.get("file_path"):
                continue
            records.append(rec)
            if rec.get("signer_id"):
                signer_ids.add(str(rec["signer_id"]))

    for sid in sorted(signer_ids):
        await db.signer.upsert(
            where={"signerId": sid},
            data={"create": {"signerId": sid}, "update": {}},
        )

    sign_rows = await db.sign.find_many()
    sign_by_label = {s.label: s for s in sign_rows}
    valid_sign_ids = {s.signId for s in sign_rows if s.signId}

    for rec in records:
        file_rel = str(rec["file_path"])
        npz_path = (DATA_DIR / file_rel).resolve()
        if not npz_path.is_relative_to(DATA_DIR.resolve()):
            continue
        exists = npz_path.exists()

        arrays: dict[str, Any] = {}
        npz_meta: dict[str, Any] = {}
        landmarks_data: dict[str, Any] | None = None
        schema_version = None
        expected_hands = None
        mirrored = False
        diagnostic = False
        sha256 = None
        size_bytes = None

        if exists:
            size_bytes = npz_path.stat().st_size
            h = hashlib.sha256()
            with npz_path.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
            sha256 = h.hexdigest()

            try:
                arrays = load_npz(npz_path)
            except Exception:
                arrays = {}

        candidate = evaluate_recording(rec, arrays, npz_path) if arrays else None

        if arrays:
            schema_version = int(np.asarray(arrays["schema_version"]).item()) if "schema_version" in arrays else None
            expected_hands = int(np.asarray(arrays["expected_hands"]).item()) if "expected_hands" in arrays else None
            mirrored = bool(np.asarray(arrays["input_frame_mirrored"]).item()) if "input_frame_mirrored" in arrays else False
            diagnostic = bool(np.asarray(arrays["diagnostic_only"]).item()) if "diagnostic_only" in arrays else False

            for key, val in arrays.items():
                arr = np.asarray(val)
                if arr.ndim == 0 and key not in {"hands", "face", "blendshapes", "pose", "timestamps"}:
                    npz_meta[key] = _to_jsonable(arr.item())

            timestamps_arr = arrays.get("timestamps")
            landmarks_data = {
                "frameCount": int(timestamps_arr.shape[0]) if timestamps_arr is not None else int(rec.get("frames") or 0),
                "timestamps": Json(timestamps_arr.tolist() if timestamps_arr is not None else []),
                "hands": Json(np.nan_to_num(arrays["hands"], nan=0.0, posinf=0.0, neginf=0.0).tolist() if "hands" in arrays else []),
                "face": Json(np.nan_to_num(arrays["face"], nan=0.0, posinf=0.0, neginf=0.0).tolist() if "face" in arrays else []),
                "blendshapes": Json(np.nan_to_num(arrays["blendshapes"], nan=0.0, posinf=0.0, neginf=0.0).tolist() if "blendshapes" in arrays else []),
                "pose": Json(np.nan_to_num(arrays["pose"], nan=0.0, posinf=0.0, neginf=0.0).tolist() if "pose" in arrays else []),
            }
            for src_key, dst_key in (
                ("raw_hand_counts", "rawHandCounts"),
                ("handedness_labels", "handednessLabels"),
                ("ambiguous_frames", "ambiguousFrames"),
                ("assignment_methods", "assignmentMethods"),
            ):
                if src_key in arrays:
                    landmarks_data[dst_key] = Json(arrays[src_key].tolist())

        label_norm = str(rec.get("label") or "").strip().upper().replace(" ", "_")
        sign_row = sign_by_label.get(label_norm)

        meta_sign_id = rec.get("sign_id")

        rec_data = {
            "signer": {"connect": {"signerId": str(rec.get("signer_id") or "UNKNOWN")}},
            "label": label_norm,
            "sign": {"connect": {"id": sign_row.id}} if sign_row else None,
            "signId": meta_sign_id,
            "category": rec.get("category"),
            "repetition": int(rec["repetition"]) if rec.get("repetition") is not None else None,
            "recordingType": rec.get("recording_type"),
            "filePath": file_rel,
            "recordingStatus": rec.get("recording_status"),
            "qualityStatus": rec.get("quality_status"),
            "reviewerId": rec.get("reviewer_id"),
            "frames": int(rec.get("frames") or 0),
            "recordingFps": float(rec["recording_fps"]) if rec.get("recording_fps") is not None else None,
            "rightDetectionRate": float(rec["right_detection_rate"]) if rec.get("right_detection_rate") is not None else None,
            "leftDetectionRate": float(rec["left_detection_rate"]) if rec.get("left_detection_rate") is not None else None,
            "bothDetectionRate": float(rec["both_detection_rate"]) if rec.get("both_detection_rate") is not None else None,
            "faceDetectionRate": float(rec["face_detection_rate"]) if rec.get("face_detection_rate") is not None else None,
            "poseDetectionRate": float(rec["pose_detection_rate"]) if rec.get("pose_detection_rate") is not None else None,
            "ambiguousFrameRate": float(rec["ambiguous_frame_rate"]) if rec.get("ambiguous_frame_rate") is not None else None,
            "recordedAt": _parse_dt(rec.get("recorded_at")),
            "schemaVersion": schema_version,
            "expectedHands": expected_hands,
            "inputFrameMirrored": mirrored,
            "diagnosticOnly": diagnostic,
            "fileExists": exists,
            "fileSizeBytes": size_bytes,
            "fileSha256": sha256,
            "evaluatedFrameCount": candidate.frame_count if candidate else 0,
            "durationMs": candidate.duration_ms if candidate else 0.0,
            "usable": candidate.usable if candidate else False,
            "qualityScore": candidate.quality_score if candidate else 0.0,
            "rightCoverage": candidate.right_coverage if candidate else 0.0,
            "leftCoverage": candidate.left_coverage if candidate else 0.0,
            "handUnionCoverage": candidate.hand_union_coverage if candidate else 0.0,
            "bothHandsCoverage": candidate.both_hands_coverage if candidate else 0.0,
            "faceCoverage": candidate.face_coverage if candidate else 0.0,
            "poseCoverage": candidate.pose_coverage if candidate else 0.0,
            "issues": list(candidate.issues) if candidate else ["Recording file missing or unreadable"],
            "warnings": list(candidate.warnings) if candidate else [],
            "linguisticValidationStatus": candidate.linguistic_validation_status if candidate else "unreviewed",
            "rawMetadata": Json(rec),
            "npzMetadata": Json(npz_meta),
        }

        saved = await db.recording.upsert(
            where={"recordingId": str(rec["recording_id"])},
            data={"create": {"recordingId": str(rec["recording_id"]), **rec_data}, "update": rec_data},
        )

        if landmarks_data is not None:
            await db.recordinglandmarks.upsert(
                where={"recordingId": saved.recordingId},
                data={
                    "create": {"recordingId": saved.recordingId, **landmarks_data},
                    "update": landmarks_data,
                },
            )

    return len(records)


async def seed_asr_evaluation(db: Prisma) -> int:
    summary_path = ASR_DIR / "summary.json"
    manifest_path = ASR_DIR / "manifest.json"
    actual_path = ASR_DIR / "actual_transcripts.json"
    csv_path = ASR_DIR / "groq_nigerian_english_eval.csv"

    summary = json.loads(summary_path.read_text(encoding="utf-8-sig")) if summary_path.exists() else {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig")) if manifest_path.exists() else {}

    actual_by_file: dict[str, dict[str, Any]] = {}
    if actual_path.exists():
        for item in json.loads(actual_path.read_text(encoding="utf-8-sig")):
            actual_by_file[str(item.get("file"))] = item

    csv_by_id: dict[str, dict[str, str]] = {}
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                csv_by_id[str(row.get("id"))] = row

    run_key = f"{summary.get('provider', 'groq')}:{summary.get('model', 'whisper-large-v3-turbo')}:{manifest.get('created_at') or summary.get('created_at') or 'default'}"
    run_row = await db.asrevaluationrun.upsert(
        where={"runKey": run_key},
        data={
            "create": {
                "runKey": run_key,
                "createdAt": _parse_dt(summary.get("created_at")),
                "provider": str(summary.get("provider") or "groq"),
                "model": str(summary.get("model") or "whisper-large-v3-turbo"),
                "endpoint": summary.get("endpoint"),
                "samplesTotal": int(summary.get("samples_total") or len(manifest.get("samples", []))),
                "overallWer": summary.get("overall_wer"),
                "notes": [str(n) for n in (summary.get("notes") or [])],
                "sourceFile": str(summary_path.relative_to(PROJECT_ROOT).as_posix()),
            },
            "update": {
                "createdAt": _parse_dt(summary.get("created_at")),
                "provider": str(summary.get("provider") or "groq"),
                "model": str(summary.get("model") or "whisper-large-v3-turbo"),
                "endpoint": summary.get("endpoint"),
                "samplesTotal": int(summary.get("samples_total") or len(manifest.get("samples", []))),
                "overallWer": summary.get("overall_wer"),
                "notes": [str(n) for n in (summary.get("notes") or [])],
            },
        },
    )

    count = 0
    for sample in manifest.get("samples", []):
        sid = str(sample.get("id"))
        filename = str(sample.get("filename") or "")
        csv_row = csv_by_id.get(sid, {})
        actual = actual_by_file.get(filename, {})

        def _f(val: Any) -> float | None:
            try:
                return float(val)
            except (TypeError, ValueError):
                return None

        local_audio = ASR_DIR / "audio" / filename
        local_rel = local_audio.relative_to(PROJECT_ROOT).as_posix() if local_audio.exists() else None

        data = {
            "run": {"connect": {"id": run_row.id}},
            "url": sample.get("url"),
            "filename": filename,
            "localAudioPath": local_rel,
            "speaker": sample.get("speaker") or csv_row.get("speaker"),
            "gender": sample.get("gender") or csv_row.get("gender"),
            "accent": sample.get("accent") or csv_row.get("accent"),
            "speed": sample.get("speed") or csv_row.get("speed"),
            "environment": sample.get("environment") or csv_row.get("environment"),
            "sampleType": sample.get("type") or csv_row.get("type"),
            "source": sample.get("source") or csv_row.get("source"),
            "consentNote": sample.get("consent_note") or csv_row.get("consent_note"),
            "groundTruth": sample.get("ground_truth") or (csv_row.get("ground_truth") or None),
            "groundTruthVerified": False,
            "transcript": actual.get("text") or csv_row.get("transcript"),
            "detectedLanguage": actual.get("language") or csv_row.get("detected_language"),
            "provider": actual.get("provider") or csv_row.get("provider") or summary.get("provider"),
            "model": actual.get("model") or csv_row.get("model") or summary.get("model"),
            "audioDurationS": _f(actual.get("audio_duration_s") or csv_row.get("api_audio_duration_seconds")),
            "processingS": _f(actual.get("processing_s") or csv_row.get("processing_seconds")),
            "segments": int(actual.get("segments") or csv_row.get("segments") or 0),
            "wer": csv_row.get("wer") or "NOT COMPUTED",
        }
        await db.asrevaluationsample.upsert(
            where={"id": sid},
            data={"create": {"id": sid, **data}, "update": data},
        )
        count += 1

    return count


async def main() -> None:
    db = Prisma()
    await db.connect()
    try:
        labels_map, dict_count = await seed_dictionary_and_signs(db)
        rec_count = await seed_recordings(db)
        asr_count = await seed_asr_evaluation(db)
        print(f"Seeded dictionary={dict_count} entry(ies), signs={len(labels_map)}, recordings={rec_count}, ASR samples={asr_count}")
        print("Recordings in DB:", await db.recording.count())
        print("Landmark sets in DB:", await db.recordinglandmarks.count())
        print("Signers in DB:", await db.signer.count())
        print("ASR evaluation samples in DB:", await db.asrevaluationsample.count())
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
