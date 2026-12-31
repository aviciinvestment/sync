# SYNC — Nigerian Sign Language Translator

SYNC is a work-in-progress Nigerian Sign Language (NSL) translation project. It currently consists of:

- A React/Vite frontend with a text-to-NSL recorded-landmark animation prototype at `/translate`, plus a separate 3D avatar prototype (technical placeholder, **not** validated NSL content).
- A FastAPI backend that resolves supported text phrases to the best technically usable recorded NPZ landmark sequence and serves frame-by-frame animation data.
- A MediaPipe Tasks multimodal data collection and inspection pipeline for building an NSL dataset.

Phase 1 audited, stabilised and reorganised the existing codebase (see `docs/AUDIT.md`). Phase 2 added the first end-to-end text-to-recorded-landmark prototype using the existing 29 NPZ recordings; no new recordings, recognition model or avatar generation were added.

## Architecture

```text
SYNC/
├── frontend/                  React 19 + TypeScript + Vite 8 + Tailwind 4
│   ├── src/                   App, pages, Canvas landmark viewer, avatar components, UI primitives
│   ├── public/assets/avatars/ sync_avatar.glb (local prototype avatar)
│   ├── package.json
│   └── ...                    Vite/TypeScript/Oxlint configuration
│
├── backend/                   FastAPI service
│   ├── app/                   main.py, schemas.py, dataset.py, sign_lookup.py
│   └── requirements.txt       Pinned Python dependencies (UTF-8)
│
├── data_collection/
│   ├── collector/
│   │   └── collect_multimodal.py      Active MediaPipe Tasks collector (schema v4)
│   ├── validators/
│   │   ├── inspect_data.py            Dataset structure, metadata & dictionary checks
│   │   └── validate_recording_quality.py  Offline quality screening
│   └── README.md              Collector and validator usage
│
├── data/
│   ├── raw/<LABEL>/           Collected NPZ recordings
│   ├── metadata/              recordings.jsonl and sign_dictionary.json
│   └── processed/             Reserved for future processed data
│
├── models/
│   └── mediapipe/             hand_landmarker.task, face_landmarker.task, pose_landmarker.task
│
├── prisma/
│   ├── schema.prisma          PostgreSQL schema for Prisma ORM (Prisma Client Python)
│   └── migrations/            Versioned SQL migrations
│
├── scripts/
│   ├── prisma_cli.py          Prisma CLI wrapper (loads .env, local engines and venv PATH)
│   └── seed_database.py       Idempotent seed script importing dataset + ASR evaluation data into PostgreSQL
│
├── docs/
│   ├── AUDIT.md               Pre-cleanup codebase audit
│   └── avatar_starter_kit/    Original starter kit ZIP and documentation
│
├── archive/                   Superseded experiments, duplicates, backups, template files
├── .venv/                     Existing Python virtual environment (Python 3.14.3)
├── proj.txt, start.txt        Original task specifications
└── README.md
```

### Data collection pipeline

`data_collection/collector/collect_multimodal.py` uses MediaPipe Tasks (`VIDEO` mode) with the three `.task` models in `models/mediapipe/`:

- Hands: 21 landmarks per hand, 2 slots (slot 0 = anatomical Right, slot 1 = anatomical Left). MediaPipe handedness labels are required; unknown or duplicate labels are rejected.
- Face: 478 landmarks and 52 blendshape scores.
- Pose: 33 landmarks with visibility.
- Monotonically increasing millisecond timestamps.

Press `S` to record a 5-second sign, then `Y` to accept (writes `data/raw/<LABEL>/sample_NNNN.npz`, schema version 4, and appends a JSONL record to `data/metadata/recordings.jsonl`) or `R` to reject (nothing saved). Press `Q` to quit. Repetition numbers are derived from accepted records for the same signer and label. Camera defaults to index `2` with `cv2.CAP_MSMF` on Windows; change `CAMERA_INDEX` if needed.

`data/metadata/sign_dictionary.json` holds the sign dictionary; `inspect_data.py` checks NPZ structure, metadata cross-references and dictionary references.

### Text-to-NSL landmark prototype (Phase 2)

- `backend/app/dataset.py` loads `data/metadata/recordings.jsonl`, `data/metadata/sign_dictionary.json` and the NPZ arrays (`hands`, `face`, `blendshapes`, `pose`, `timestamps`). It scores each recording on hand/face/pose tracking coverage and selects the best technically usable sequence; unsuitable recordings are rejected instead of fabricating motion.
- `backend/app/sign_lookup.py` normalises user text and builds aliases from the dictionary (`gloss`, `english_meanings`) and recording labels.
- `POST /translate` returns the matched `sign_units` with an `animation_endpoint`; `GET /signs` lists supported phrases and their usable recording counts; `GET /signs/{sign_key}/animation` returns frame-by-frame landmark arrays, timestamps and recording quality info (optionally filtered by `recording_id`).
- `frontend/src/pages/SignTranslate.tsx` (`/translate`) calls the backend and renders recorded landmarks with a separate Canvas-based `LandmarkViewer` (MediaPipe-style hand, face and pose connections), playback controls, speed selector, progress scrubber and recording selector.
- The existing Three.js avatar prototype is preserved unchanged at `/avatar-demo` and `/avatar-dev`. Supported phrases in this prototype are `HELLO` and `GOOD MORNING`; `GOOD_AFTERNOON` has recordings but none meet the minimum hand-tracking threshold.
- Technical quality screening is **not** linguistic validation: only `NSL_GREETINGS_001` (`HELLO`) appears in `sign_dictionary.json`, and its `linguistic_review.status` is `pending`. The UI states this limitation explicitly.

## Installation

The existing Python virtual environment is at `.venv/` (no packages were added or removed).

```powershell
# Python dependencies (only needed if recreating the environment)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# Frontend dependencies
cd frontend
npm install
```

## Running the frontend

```powershell
cd frontend
npm run dev
```

Other frontend scripts: `npm run build` (`tsc -b && vite build`), `npm run lint` (`oxlint`), `npm run preview`.

## Running the backend

```powershell
.venv\Scripts\Activate.ps1
cd backend
uvicorn app.main:app --reload --port 8000
```

Routes: `GET /`, `GET /health`, `GET /signs`, `POST /translate` with `{"text": "hello"}`, and `GET /signs/HELLO/animation` (optional `?recording_id=...`). Interactive docs at `http://localhost:8000/docs`. The frontend defaults to `http://localhost:8000` and can be overridden with `VITE_API_BASE_URL`.

## PostgreSQL database with Prisma ORM

The backend stores dataset and evaluation data in a PostgreSQL database (`sync_db`) using **Prisma ORM** (`prisma==0.15.0` Python client, Prisma CLI `5.17.0`).

- **Connection**: configured via `DATABASE_URL` in root `.env` (example value in `.env.example`: `postgresql://sync_user:sync_dev_password@localhost:5432/sync_db?schema=public`).
- **Schema**: `prisma/schema.prisma`, baseline migration `prisma/migrations/20261230163000_init/migration.sql`.
- **Tables**:
  - `dictionaries` — dictionary version, language and language code from `data/metadata/sign_dictionary.json`.
  - `signs` — sign entries for all labels (`HELLO`, `GOOD_MORNING`, `GOOD_AFTERNOON`), with `sign_id` (`NSL_GREETINGS_001` where assigned), gloss, phrase, English meanings, hand configuration, linguistic info, regional variants and linguistic review fields; linked to dictionaries and signers.
  - `signers` — signers referenced by recordings and the dictionary.
  - `recordings` — all 29 metadata rows from `recordings.jsonl` (every original field preserved in `raw_metadata`), plus file size/SHA-256, NPZ scalar flags (`schema_version`, `expected_hands`, `diagnostic_only`, `input_frame_mirrored`), and computed technical quality metrics (coverage, `usable`, `quality_score`, `issues`, `warnings`, linguistic validation status).
  - `recording_landmarks` — full landmark arrays from the NPZ files (`hands`, `face`, `blendshapes`, `pose`, `timestamps`, plus `raw_hand_counts`, `handedness_labels`, `ambiguous_frames`, `assignment_methods`) for all 19 NPZ files present on disk. The 10 `GOOD_AFTERNOON` metadata rows reference NPZ files not present in `data/raw/`, so they are stored with `file_exists = false` and no fabricated landmark arrays.
  - `asr_evaluation_runs` and `asr_evaluation_samples` — Groq Nigerian-English ASR evaluation summary, notes and all 6 public samples (metadata, ground truth, unverified-transcript flag, transcripts, durations, WER status) from `docs/asr_evaluation/`.

### Starting PostgreSQL (this machine)

PostgreSQL 19 is installed at `C:\Program Files\PostgreSQL\19` without a registered Windows service. Start/stop it with:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\pg_ctl.exe" start -D "C:\Program Files\PostgreSQL\19\data" -w
& "C:\Program Files\PostgreSQL\19\bin\pg_ctl.exe" stop -D "C:\Program Files\PostgreSQL\19\data" -w
```

### Pushing schema, generating Prisma client and seeding data

Run from the repository root using the project virtual environment:

```powershell
.venv\Scripts\python.exe scripts\prisma_cli.py db push
.venv\Scripts\python.exe scripts\prisma_cli.py generate
.venv\Scripts\python.exe scripts\seed_database.py
```

`scripts/prisma_cli.py` and `backend/app/db.py` point Prisma at locally cached engine binaries (`%USERPROFILE%\.cache\prisma-python\query-engine-windows.exe` and the npm `@prisma/engines` schema engine) so Prisma does not re-download engines or bootstrap a separate Node environment.

### Backend database integration

`backend/app/db.py` manages a Prisma client on a dedicated background event loop. `backend/app/dataset.py` reads recording metadata, sign dictionary and landmark arrays from PostgreSQL via Prisma first (with short-lived caching), and transparently falls back to `recordings.jsonl`, `sign_dictionary.json` and NPZ files if PostgreSQL is unreachable. No API response schemas changed.

### Database tests

```powershell
.venv\Scripts\python.exe -m pytest backend/tests/test_database.py -v
```

## Running data collection

```powershell
.venv\Scripts\Activate.ps1
python data_collection/collector/collect_multimodal.py
```

Inspecting existing recordings (read-only):

```powershell
python data_collection/validators/inspect_data.py
python data_collection/validators/validate_recording_quality.py
```

All three scripts resolve `data/` and `models/` from the repository root, so they can be run from any working directory.

## Data and model locations

- **Collected recordings**: `data/raw/<LABEL>/sample_NNNN.npz` (29 recordings currently: `HELLO`, `GOOD_MORNING`, `GOOD_AFTERNOON`).
- **Metadata**: `data/metadata/recordings.jsonl` (29 records) and `data/metadata/sign_dictionary.json` (1 dictionary entry, `NSL_GREETINGS_001` / `HELLO`).
- **MediaPipe models**: `models/mediapipe/{hand,face,pose}_landmarker.task`.
- **Avatar asset**: `frontend/public/assets/avatars/sync_avatar.glb` (served at `/assets/avatars/sync_avatar.glb`).

## Reorganisation log

### Relocated

| From | To | Reason |
|---|---|---|
| Root React/Vite files and `src/`, `public/`, `node_modules/`, `dist/` | `frontend/` | Isolate the frontend app; all relative configs moved together unchanged |
| `sync-ai/app/`, `sync-ai/requirements.txt` | `backend/` | Isolate the FastAPI backend |
| `sync-ai/collect_multimodal.py` | `data_collection/collector/` | Active multimodal collector |
| `sync-ai/inspect_data.py`, `validate_recording_quality.py` | `data_collection/validators/` | Dataset inspection and quality screening |
| `sync-ai/data/` | `data/` | Dataset at top level; path constants updated |
| `sync-ai/models/mediapipe/` | `models/mediapipe/` | MediaPipe model assets at top level (moved, not copied) |
| `sync-ai/.venv/` | `.venv/` | Preserve the existing virtual environment intact |
| `SYNC_Avatar_Starter_Kit.zip`, `tmp_avatar_kit/sync_starter_kit/` | `docs/avatar_starter_kit/` | Preserve supplied starter kit and integration notes |
| `src/App.css`, `src/assets/{react.svg,vite.svg,hero.png}` | `archive/frontend-template/` | Unused Vite template leftovers |
| `data/metadata/recordings.jsonl.bak`, `data/raw/HELLO/sample_0001.npz.bak` | `archive/data-backups/` | Data backups preserved out of the active dataset |
| `data/nsl/` | `archive/legacy-data/nsl/` | Early MediaPipe Holistic-era placeholder config/annotations |

### Archived (not deleted)

| File(s) | Reason |
|---|---|
| `archive/duplicate/collect_multimodal_backup.py` | Byte-identical duplicate of `collect_multimodal.py` |
| `archive/legacy-collection/collect_data.py` | Superseded hand-only collector |
| `archive/legacy-experiments/{camera_live_test,face_test,pose_test,multimodal_test,test_hand_detection,test_hand_landmarker}.py` | Early camera/image smoke tests with relative model paths and import-time camera init |
| `archive/legacy-validators/{validate_face_landmarks,validate_pose_landmarks,validate_hand_landmarks}.py` | Abandoned live overlay validators; `validate_hand_landmarks.py` also contains two verbatim copies of itself |
| `archive/legacy-preprocessing/{preprocessing,test_preprocessing}.py` | Legacy hand-only normalisation used only by its own test |
| `archive/empty-stubs/{evaluate.py,train_retriever.py,sync-ai_README.md}` | Empty placeholders for the unbuilt training phase |
| `archive/phase1-placeholder-backend/{phrase_store.py,retrieval.py}` | Phase 1 exact-match placeholder modules replaced by `dataset.py` / `sign_lookup.py` |

### Removed

- Only empty directories and generated `__pycache__` folders (no source code, recordings, models or dependencies were deleted).
- `backend/requirements.txt` was converted from UTF-16 LE to UTF-8; the 81 pinned packages are unchanged.

## Known limitations

- `inspect_data.py` reports cross-reference errors (`missing sign_id`) for 28 of 29 recordings because only `SIGNER_001_HELLO_001` has a `sign_id` in metadata/NPZ. This is pre-existing dataset state; no recordings or metadata were modified.
- `validate_recording_quality.py` reports pre-existing tracking/timing warnings for some recordings.
- Only `HELLO` and `GOOD MORNING` have usable recorded landmark sequences; other text returns a clear unsupported/no-suitable-recording message instead of fabricated movement.
- Most recordings lack a `sign_id` in metadata, so `inspect_data.py` cross-references cannot be resolved for them; Phase 2 matches via recording labels and the single dictionary entry.
- The prototype `sync_avatar.glb` is a technical placeholder with generic movements, not validated NSL signs.
- `npm run lint` has one pre-existing warning in `frontend/src/components/ui/button.tsx:43`; `npm run build` has a chunk-size warning for the lazy-loaded `AvatarStage` bundle.

## Android (Capacitor)

The existing React/Vite frontend is wrapped for Android with Capacitor (app id com.sync.nsl, app name SYNC). The web app remains the same.

### Requirements
- Node.js 22+ (Capacitor 8 requires Node >= 22)
- Java/JDK 21
- Android SDK installed (Android platform 34/36 and build-tools available)
- ANDROID_HOME or ANDROID_SDK_ROOT set to your Android SDK (example: C:\Users\HP\AppData\Local\Android\Sdk)

### API URL for Android
Android cannot use localhost to reach the backend running on your computer.
- Web dev default: http://localhost:8000
- Android emulator (backend on the same Windows machine): http://10.0.2.2:8000 (default when no VITE_API_BASE_URL is set on native)
- Physical Android device on same Wi-Fi as the backend machine: http://<YOUR_COMPUTER_LAN_IP>:8000

Set before building/syncing:
`powershell
cd frontend
copy .env.example .env
# edit .env and set VITE_API_BASE_URL
`

Run the backend so a phone/emulator can reach it:
`powershell
.\.venv\Scripts\Activate.ps1
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
`

### Android commands
`powershell
cd frontend
npm run build
npx cap sync android
npx cap open android      # optional, opens Android Studio
`

Build debug APK (Windows, with Android SDK installed):
`powershell
cd frontend
npm run build
npx cap sync android
cd android
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
.\gradlew.bat assembleDebug
`

APK output:
rontend/android/app/build/outputs/apk/debug/app-debug.apk

### Notes
- Microphone and internet permissions are declared for foreground voice-note recording/upload.
- No background microphone service or overlay is implemented in this milestone.
- Do not put Groq keys in frontend env/files; Groq stays on the backend.
