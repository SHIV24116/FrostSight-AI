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

## AWS

`aws/template.yaml` provisions a private S3 bucket, DynamoDB event table with camera/time index, Lambda ingestion, and SNS topic/email subscription. `aws/ingest.py` deduplicates by `event_id`; high severity requests SNS email and records notification status. The recipient must confirm the SNS subscription. Upload the Lambda artifact to the supplied artifact bucket at `frostsight/backend-aws.zip` before deploying. No resources are deployed by this repository.

To package on PowerShell, run `Compress-Archive -Path aws\ingest.py -DestinationPath backend-aws.zip`, then upload it with `aws s3 cp backend-aws.zip s3://ARTIFACT_BUCKET/frostsight/backend-aws.zip`. Deploy with `aws cloudformation deploy --template-file aws\template.yaml --stack-name frostsight-backend --capabilities CAPABILITY_IAM --parameter-overrides BucketName=UNIQUE_EVENT_BUCKET ArtifactBucket=ARTIFACT_BUCKET NotificationEmail=operator@example.com`. Use your chosen bucket names and a real notification address.

For API S3 delivery configure bucket/table/topic/region using the corresponding `FROSTSIGHT_` environment settings and AWS's standard role/credential chain. Never store credentials in `.env` committed to Git. For deployment, grant the API role only `s3:PutObject` on `events/*`; Lambda uses its scoped role. Temporary URLs should be generated server side with a short expiration.

## Checks

From the root run `python -m pytest backend/tests ai_engine/tests`. The test suite uses a
temporary video to exercise CV-only capture, snapshots and session isolation.
