# Backend and AWS

FastAPI runs one local capture session at a time. The default `real` mode loads
`cv_engine/models/fog_v2.joblib` once and opens a fresh adaptive processor per
session. It also loads YOLOv8n from `ai_engine/models/yolov8n.pt` at startup.
The weights are ignored by Git. Allow internet access on the first run or set
`FROSTSIGHT_AI_MODEL` to a trusted local weights file. The fog classifier is
a development model. Validate it on local conditions before
relying on alerts. Only load trusted joblib files. Set `FROSTSIGHT_MODEL_PATH`
to use another compatible bundle.

## Local development

From the **repository root**, use the shared Python environment (tested with
Python 3.15). Use one OpenCV package only. Start the API in terminal one.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In terminal two run `cd frontend`, `npm ci` on a new checkout, then `npm run dev`.
Open the URL Vite prints. Under Live Monitoring choose a video and select
Upload and start. Start camera uses a device on the backend host. Stop the
current session before switching inputs. Demo mode remains available in Settings.

The API exposes docs at http://127.0.0.1:8000/docs. Local uploads and event
snapshots remain under `backend/.frostsight/` until removed. Configure settings
in `backend/.env` or the environment with the `FROSTSIGHT_` prefix. Common
options are `DEFAULT_CAMERA_INDEX`, `CAMERA_STRIDE`, `DEFAULT_LOCATION`,
`CORS_ORIGINS` and `ENGINE_MODE`. No AWS credentials are required locally.

## API

- `POST /api/upload`: multipart `file`; size, extension and decode validation; returns opaque `video_id`.
- `POST /api/camera/start`: `{camera_id, mode, video_id?}`; returns `{session_id,state}`.
- `POST /api/camera/stop`: `{session_id}`.
- `GET /api/samples?session_id=...&after=...` returns processed frame metrics after an exclusive frame ID, bounded to the latest 3,600 frames of the current session.
- `GET /api/status`, `WS /ws/metrics`: shared frame contract.
- `GET /api/stream/original`, `/api/stream/enhanced`: MJPEG.
- `GET /api/frames/{session_id}/{frame_id}/{view}`: JPEG from bounded paired cache.
- `GET /api/events?camera_id=...`: newest first event contract; local snapshots use API URLs.

Status wraps the latest frame in `frame` and includes session state and
`engine_mode`. WebSocket messages are bare frames. Use session state for
end of playback. Uploaded footage follows the source timeline as processing
speed permits. Pause uses the paired JPEG cache.

- `cv` runs real capture, classification, enhancement and visibility events.
  Empty objects and zero counts represent unavailable AI in the v1 contract.
- `fake` explicitly selects synthetic CV and AI for testing.
- `real` runs detection on original and enhanced frames, matches detections
  and tracks enhanced objects per session. Unknown visibility suppresses
  detections. A persistent enhanced-only person can trigger UNCERTAIN_PERSON.
  If the AI weights are unavailable, explicitly set `FROSTSIGHT_ENGINE_MODE=cv`
  before starting the server to run without AI.

## AWS event delivery

[Deployment guide](aws/README.md) · [Example configuration](.env.example) · [Verified test results](../docs/aws-verification.md)

The [session pipeline](app/pipeline.py) saves each event locally before scheduling uploads. Setting both `FROSTSIGHT_S3_BUCKET` and `FROSTSIGHT_DYNAMODB_TABLE` enables the [Boto3 adapter](app/aws.py). Inference stays local. Use a dedicated profile and keep the API bound to loopback. It serves one shared session and has no per-user authorization.

- `GET /api/events` merges DynamoDB history with the local store and sorts newest first. An optional `camera_id` selects the camera index. If AWS is unavailable, the API keeps serving local events.
- Matching local records retain `GET /api/events/{event_id}/{view}.jpg` links. For cloud-only events the API generates S3 links with a 15-minute lifetime. Refresh history to renew them.
- Lambda owns high-severity SNS publication. A dashboard notification means an event exists. Check `notification_status` for publication status and the receiving mailbox for delivery.

## Checks

From the root run `python -m pytest backend/tests ai_engine/tests`. The test suite uses a
temporary video to exercise CV-only capture, snapshots and session isolation.
