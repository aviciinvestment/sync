# SYNC Codebase Audit (pre-cleanup)

Date: 2026-12-28

## 1. Architecture as found

SYNC is a hybrid project at `C:\Users\HP\Sync`:

- **Frontend (root)**: React 19 + TypeScript + Vite 8 + Tailwind 4, React Router 7, Three.js (raw `GLTFLoader`/`AnimationMixer` + `OrbitControls`, not React Three Fiber), lucide-react. Entry `src/main.tsx` -> `src/App.tsx` with routes `/`, `/translate`, `/avatar-dev`, `/conversation`, `/history`, `/profile`. `src/components/avatar/AvatarStage.tsx` lazy-loads `/assets/avatars/sync_avatar.glb` (733 KB, 11 demo clips read at runtime); `AvatarAnimationController.tsx` selects clips. `TranslateExperience.tsx` and `AvatarDev.tsx` hold UI control state. The frontend currently makes **no HTTP calls** to the backend; translation is a static UI demo with hardcoded segments (`Hello`, `how are you`, `today`).
- **Python project (`sync-ai/`)**: Python 3.14.3 virtual environment at `sync-ai/.venv` (~1.5 GB) with FastAPI 0.168.3, MediaPipe Tasks 1.5.0, NumPy 2.5.5, OpenCV 5.1.0.95, PyTorch 2.16.0+cpu, plus NLP/training deps (sentence-transformers, transformers, scikit-learn, pytest). `requirements.txt` is UTF-16 LE encoded.
- **Backend (`sync-ai/app/`)**: FastAPI app (`main.py`) with `GET /`, `GET /health`, `POST /translate`. `retrieval.py` -> `phrase_store.py` is an exact-match baseline with three placeholder phrases (`hello`, `thank you`, `good morning`) returning placeholder `animation_id`s (e.g. `hello_001`). `schemas.py` defines Pydantic request/response models.
- **Data collection (`sync-ai/collect_multimodal.py`)**: the active MediaPipe Tasks collector. Initialises `HandLandmarker` (2 hands, 21 landmarks), `FaceLandmarker` (478 landmarks + 52 blendshapes), `PoseLandmarker` (33 landmarks with visibility) in VIDEO mode with monotonically increasing ms timestamps; `extract_hands()` assigns anatomical Right -> slot 0, Left -> slot 1 and rejects unknown/duplicate labels (no screen-position fallback). 5-second recordings with `S` to record, `Y` accept / `R` reject review, saving compressed NPZ schema v4 (`data/raw/<LABEL>/sample_NNNN.npz`) and appending JSONL metadata (`data/metadata/recordings.jsonl`). All paths are derived from `Path(__file__).resolve().parent`.
- **Dataset (`sync-ai/data/`)**: 29 active NPZ recordings in `raw/HELLO` (10), `raw/GOOD_MORNING` (9), `raw/GOOD_AFTERNOON` (10); `metadata/recordings.jsonl` (29 lines, includes 10 uncommitted GOOD_AFTERNOON entries), `metadata/sign_dictionary.json` (1 sign: `NSL_GREETINGS_001` / `HELLO`), `metadata/recordings.jsonl.bak`, `raw/HELLO/sample_0001.npz.bak`. Legacy research placeholders under `data/nsl/` (MediaPipe Holistic-era config, empty annotations/CSV, one test image) and empty `data/asl_research/`, `data/processed/`.
- **Models (`sync-ai/models/mediapipe/`)**: `hand_landmarker.task`, `face_landmarker.task`, `pose_landmarker.task` (~20 MB total).
- **Inspection (`sync-ai/inspect_data.py`)**: dataset inspector v5 — checks NPZ shapes (`hands (T,2,21,3)`, `face (T,478,3)`, `blendshapes (T,52)`, `pose (T,33,4)`, `timestamps (T,)`), metadata/dictionary cross-references, timestamps, detection rates. `validate_recording_quality.py` adds complementary screening (frame gaps, out-of-frame rate, wrist jumps).
- **Avatar starter kit**: `SYNC_Avatar_Starter_Kit.zip` and extracted `tmp_avatar_kit/sync_starter_kit/` (README.md, INTEGRATION_NOTES.md, standalone viewer, duplicate `sync_avatar.glb`).

## 2. Baseline verification (before any changes)

- `npm run lint`: passes, 1 pre-existing warning in `src/components/ui/button.tsx:43` (`react/only-export-components`).
- `npm run build`: passes (`tsc -b && vite build`), 2255 modules, chunk-size warning for the lazy `AvatarStage` bundle.
- FastAPI (`TestClient`): `GET /`, `GET /health`, `POST /translate` all 200 as expected.
- `python inspect_data.py`: 29 recordings, 1 PASS, 28 FAIL — all failures are pre-existing missing `sign_id` cross-references (only `HELLO_001` has `sign_id`); no structural NPZ failures.
- `python validate_recording_quality.py`: 29 recordings, 19 errors, 22 warnings (pre-existing quality screening).
- `python test_preprocessing.py`: passes (`(57, 126)` float32).
- `collect_multimodal.py` imports cleanly; all three MediaPipe model files resolve and landmarker options construct.

## 3. Redundant / obsolete files identified

| File(s) | Finding |
|---|---|
| `collect_multimodal_backup.py` | Byte-identical SHA-256 duplicate of `collect_multimodal.py` |
| `collect_data.py` | Superseded hand-only collector (no face/pose/blendshapes); initialises camera at import |
| `camera_live_test.py`, `face_test.py`, `pose_test.py`, `multimodal_test.py`, `test_hand_detection.py`, `test_hand_landmarker.py` | Early single-modality / image smoke tests using relative model paths and top-level camera/landmarker init; superseded by `collect_multimodal.py` |
| `validate_face_landmarks.py`, `validate_pose_landmarks.py`, `validate_hand_landmarks.py` | Abandoned live-camera overlay visualisers; `validate_hand_landmarks.py` contains two verbatim copies of its own code (712 lines) |
| `utils/preprocessing.py` + `test_preprocessing.py` | Legacy hand-only 126-dim normalisation; not imported by collector, backend or inspector (only by its own test) |
| `training/evaluate.py`, `training/train_retriever.py`, `sync-ai/README.md`, `src/App.css` | 0-byte placeholders / unused template stylesheet |
| `src/assets/react.svg`, `src/assets/vite.svg`, `src/assets/hero.png` | Unused Vite template assets |
| `data/metadata/recordings.jsonl.bak`, `data/raw/HELLO/sample_0001.npz.bak` | Backups of existing data; preserved in archive rather than deleted |
| `data/nsl/*` | Early MediaPipe Holistic-era placeholder config/annotations; preserved in archive |

## 4. Planned reorganisation

- `frontend/`: existing React/Vite app (including `node_modules`, `dist`, configs) moved intact.
- `backend/`: `app/` + `requirements.txt` (encoding normalised UTF-16 -> UTF-8, dependencies unchanged).
- `data_collection/`: `collector/collect_multimodal.py`, `validators/inspect_data.py`, `validators/validate_recording_quality.py`, `README.md`.
- `data/`: `raw/`, `metadata/`, `processed/` moved from `sync-ai/data` with path constants updated; existing recordings and metadata untouched.
- `models/mediapipe/`: three `.task` models moved (not duplicated).
- `.venv/`: existing Python virtual environment moved from `sync-ai/.venv` (no packages added/removed).
- `docs/`: audit report + original avatar starter kit and documentation.
- `archive/`: all uncertain/obsolete files, backups and template leftovers.

No training, translation, or text-to-sign functionality will be added in this phase.
