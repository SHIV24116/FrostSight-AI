# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

FrostSight AI is a fog-visibility monitoring demo for one campus camera. Four independently-owned folders exchange data through the contracts in `contracts/`:

- `cv_engine/` — capture, fog classification (Random Forest), enhancement (CLAHE / dark-channel prior)
- `ai_engine/` — YOLOv8n detection on both views, original↔enhanced matching, ByteTrack tracking, evidence statuses
- `backend/` — FastAPI session pipeline, event rules, local store, optional AWS delivery
- `frontend/` — React/Vite operator dashboard (Overview, Live, History)

`contracts/README.md`, `contracts/frame.json` and `contracts/event.json` are the shared interface. Change a shared field, unit, route or threshold in contracts first, with updated examples, before touching producers or consumers. Both engines are local Python libraries and must not import each other.

## Commands

Backend (from repository root; run with the backend/cv environment):

```bash
python -m pytest backend/tests
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

AI engine has its own environment because it needs Ultralytics/torch, which the backend does not:

```bash
python3.12 -m venv ai_engine/.venv
ai_engine/.venv/bin/pip install -r ai_engine/requirements.txt
ai_engine/.venv/bin/python -m pytest ai_engine/tests
ai_engine/.venv/bin/python -m pytest ai_engine/tests/test_matching.py::test_different_classes_never_match_even_with_full_overlap
```

To run the backend in `real` mode, install `ai_engine/requirements.txt` into the backend environment too — `backend/app/engines.py` imports `ai_engine` at startup.

Frontend:

```bash
cd frontend && npm ci && npm run dev
node --test frontend/tests/data.test.js
npm run build
```

Vite proxies `/api` and `/ws` to `http://127.0.0.1:8000`; override with `FROSTSIGHT_BACKEND_URL`.

## Architecture

Frame flow for one live session (`backend/app/pipeline.py`):

1. `CVPipeline.session()` yields a stateful `process(original, mode)`; `frames(source, stride)` yields `(frame_id, source_ms, original)` at 640×360 BGR.
2. CV returns `{enhanced, fog_level, method, warning}`; the same `original`/`enhanced` pair goes to `ai_engine.analyze(session_id, frame_id, original, enhanced, fog_level)`.
3. AI returns `objects` plus the four count fields; the backend assembles `FrameResult`, runs `EventRules`, caches paired JPEGs, and pushes the frame to the status endpoint and `/ws/metrics`.
4. Qualifying events are stored locally and, when configured, delivered to S3 → Lambda → DynamoDB/SNS.

Engine selection is `FROSTSIGHT_ENGINE_MODE`: `cv` (real CV, empty AI results), `real` (real CV + `ai_engine`), `fake` (synthetic CV and AI, used by backend tests).

AI engine internals (`ai_engine/__init__.py` is the only public surface — `analyze`, `reset`, `warmup`, `configure`):

- `detection/detector.py` — lazy singleton YOLOv8n; letterbox to 640, undo padding, clip to source pixels; keeps COCO IDs 0,1,2,3,5,7 only.
- `matching/matching.py` — same-class greedy IoU matching above 0.5, deterministic tie-break.
- `tracking/tracker.py` — one ByteTrack plus one five-frame history per session; persistence needs 4 of the last 5 processed frames and always the current frame.
- `uncertainty/evidence.py` — assigns `consistent`/`persistent`/`unstable`/`insufficient_visibility` and computes counts. Row order: matched, then enhanced-only, then original-only.

Status semantics that are easy to get wrong: `unknown` fog means no detection runs, counts are zero, and the frame still advances tracking as a miss; an original-only loss must stay in `objects` as an unverified row; higher confidence alone never upgrades a row to `consistent`.

## Configuration and generated files

- Backend settings use the `FROSTSIGHT_` prefix in `backend/.env` (`ENGINE_MODE`, `MODEL_PATH`, `CAMERA_STRIDE`, AWS names). CV model: `cv_engine/models/fog_v2.joblib`.
- AI weights default to `ai_engine/models/yolov8n.pt` (downloaded on first detection) and can be overridden with `FROSTSIGHT_AI_MODEL`.
- Uploads and event snapshots land under `backend/.frostsight/`. Keep clips, datasets, weights and credentials out of commits.
