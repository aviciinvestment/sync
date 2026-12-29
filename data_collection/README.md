# SYNC Data Collection & Validation

This directory contains the active multimodal Nigerian Sign Language (NSL) data collection pipeline and its read-only validators. All scripts resolve `data/` and `models/` relative to the repository root, so they can be run from any working directory.

## Requirements

Use the existing virtual environment at the repository root (`.venv/`):

```powershell
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt   # only if recreating the environment
```

MediaPipe models are in `models/mediapipe/`:

- `hand_landmarker.task`
- `face_landmarker.task`
- `pose_landmarker.task`

## Collector — `collector/collect_multimodal.py`

```powershell
python data_collection/collector/collect_multimodal.py
```

The collector is interactive and uses MediaPipe Tasks in `VIDEO` mode:

| Modality | Captured data |
|---|---|
| Hands | 21 landmarks per hand in 2 slots (slot 0 = anatomical Right, slot 1 = anatomical Left) |
| Face | 478 landmarks |
| Blendshapes | 52 scores |
| Pose | 33 landmarks with visibility |
| Timing | Monotonically increasing millisecond timestamps |

Hand-slot assignment relies on unique MediaPipe handedness labels; unknown, duplicate or conflicting labels are rejected rather than guessed from screen position.

### Workflow

1. Enter signer ID, category, approved sign label/gloss, and expected hand count (1 or 2). The next repetition number is computed from accepted records in `data/metadata/recordings.jsonl`.
2. Camera opens on `CAMERA_INDEX = 2` (`cv2.CAP_MSMF`, 640x480). Change `CAMERA_INDEX` near the top of the script if your camera is on a different index.
3. Press `S` to start a 5-second recording (`RECORD_SECONDS = 5`).
4. At the end of the recording, review the printed coverage statistics:
   - `Y` accepts: writes `data/raw/<LABEL>/sample_NNNN.npz` (schema version 4) and appends a JSONL record to `data/metadata/recordings.jsonl`.
   - `R` rejects: nothing is saved and no metadata is appended.
5. Press `Q` to quit and release the camera.

`INPUT_FRAME_MIRRORED = False` by default; keep this consistent across sessions.

## Validators (read-only)

```powershell
python data_collection/validators/inspect_data.py
python data_collection/validators/validate_recording_quality.py
```

- `inspect_data.py` — checks NPZ field shapes (`hands`, `face`, `blendshapes`, `pose`, `timestamps`), metadata consistency, timestamps, detection rates, `sign_dictionary.json` cross-references and reverse references.
- `validate_recording_quality.py` — extra engineering screening for frame gaps, out-of-frame rates and wrist-jump discontinuities.

Neither validator modifies recordings or metadata. Technical checks do not establish linguistic correctness of NSL signs.

## Data layout

```text
data/
├── raw/<LABEL>/sample_NNNN.npz
├── metadata/
│   ├── recordings.jsonl
│   └── sign_dictionary.json
└── processed/
```

`file_path` entries in `recordings.jsonl` are POSIX-style paths relative to `data/` (e.g. `raw/HELLO/sample_0001.npz`). Do not edit existing recordings or metadata manually; backups of prior metadata and one NPZ are in `archive/data-backups/`.
