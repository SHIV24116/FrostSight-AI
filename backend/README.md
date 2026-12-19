# Backend and AWS

FastAPI is the integration point between React, the CV engine and AI engine. Local development defaults to deterministic fake engines and a disk backed event store. Engine adapters follow `contracts/README.md`: capture yields `(frame_id, source_ms, original)`; CV returns the enhanced array and visibility metadata; AI analyzes the same original/enhanced pair. No AWS credentials are needed for local mode.

## Setup

Use Python 3.10 or newer. From this folder:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000`; OpenAPI is at `/docs`. Uploads and local event snapshots are stored under `.frostsight/` and should not be committed. Configure with `FROSTSIGHT_`-prefixed environment variables: `CORS_ORIGINS`, `DEFAULT_CAMERA_INDEX`, `CAMERA_STRIDE`, and `ENGINE_MODE` (`fake` or `real`). For AWS delivery also set `S3_BUCKET`, `DYNAMODB_TABLE`, `SNS_TOPIC_ARN`, and `AWS_REGION`; credentials come from the AWS role/provider chain. Set `CORS_ORIGINS` to the React origin. Do not commit credentials or `.env`.

## API

- `POST /api/upload`: multipart `file`; size, extension and decode validation; returns opaque `video_id`.
- `POST /api/camera/start`: `{camera_id, mode, video_id?}`; returns `{session_id,state}`.
- `POST /api/camera/stop`: `{session_id}`.
- `GET /api/status`, `WS /ws/metrics`: shared frame contract.
- `GET /api/stream/original`, `/api/stream/enhanced`: MJPEG.
- `GET /api/frames/{session_id}/{frame_id}/{view}`: JPEG from bounded paired cache.
- `GET /api/events?camera_id=...`: newest first event contract; local snapshots use API URLs.

`app.engines` defaults to deterministic fake engines. Set `FROSTSIGHT_ENGINE_MODE=real` to load the module-level public functions specified in the contracts. The current repository has no CV or AI implementation files, only their READMEs, so real capture, uploaded clip playback, and model inference remain unverified. Fake capture emits five frames for repeatable demos.

Sample fake frame summary at the end of a run: `camera_id=CAM_01`, `frame_id=5`, `fog_level=dense`, `original_objects=1`, `enhanced_objects=2`, `consistent_objects=1`, `unverified_objects=1`; the AI stand-in marks the car consistent and the persistent person as enhanced-only. Full field spelling and shape follow [the shared frame example](../contracts/frame.json).

## AWS

`aws/template.yaml` provisions a private S3 bucket, DynamoDB event table with camera/time index, Lambda ingestion, and SNS topic/email subscription. `aws/ingest.py` deduplicates by `event_id`; high severity requests SNS email and records notification status. The recipient must confirm the SNS subscription. Upload the Lambda artifact to the supplied artifact bucket at `frostsight/backend-aws.zip` before deploying. No resources are deployed by this repository.

To package on PowerShell, run `Compress-Archive -Path aws\ingest.py -DestinationPath backend-aws.zip`, then upload it with `aws s3 cp backend-aws.zip s3://ARTIFACT_BUCKET/frostsight/backend-aws.zip`. Deploy with `aws cloudformation deploy --template-file aws\template.yaml --stack-name frostsight-backend --capabilities CAPABILITY_IAM --parameter-overrides BucketName=UNIQUE_EVENT_BUCKET ArtifactBucket=ARTIFACT_BUCKET NotificationEmail=operator@example.com`. Use your chosen bucket names and a real notification address.

For API S3 delivery configure bucket/table/topic/region using the corresponding `FROSTSIGHT_` environment settings and AWS's standard role/credential chain. Never store credentials in `.env` committed to Git. For deployment, grant the API role only `s3:PutObject` on `events/*`; Lambda uses its scoped role. Temporary URLs should be generated server side with a short expiration.

## Checks

Install `requirements-dev.txt` and run `python -m pytest tests`. The integrated CV and AI libraries are external sibling modules and must be present and injected before claiming real end-to-end inference. Timed fake replay is covered by the backend tests.
