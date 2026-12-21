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

## Optional AWS deployment (EC2 + Amplify)

The S3 demo and local backend use the default event stack. Leave
`EnableBackendHosting=false` for that setup. The following example sets it to
`true` for a separate container deployment. If updating a stack that already
uses the ECR repository and EC2 profile, keep it set to `true` to retain them.
Review costs and restrict access to trusted users before exposing the API.

The root `Dockerfile` packages the FastAPI backend and its local CV/AI modules.
The CloudFormation stack below provisions only the event services, an ECR
repository, and an EC2 instance profile; it does not create an EC2 instance,
domain, HTTPS endpoint, or Amplify app. Deploy in one AWS region (the default
is `ap-south-1`). Use an AWS CLI profile for an account identity authorized
to deploy the CloudFormation resources, create IAM roles/profiles, and push
images to ECR. Never paste credentials into chat or commit them to the
repository.

1. Create a private artifact bucket with a globally unique name, then package
   and upload the Lambda handler. Replace the example names with your own:

   ```sh
   aws s3 mb s3://YOUR_ARTIFACT_BUCKET --region ap-south-1
   aws s3api put-public-access-block \
     --bucket YOUR_ARTIFACT_BUCKET \
     --public-access-block-configuration \
       BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
   mkdir -p .build
   zip -j .build/backend-aws.zip backend/aws/ingest.py
   aws s3 cp .build/backend-aws.zip s3://YOUR_ARTIFACT_BUCKET/frostsight/backend-aws.zip
   ```

2. Deploy the event stack. `BucketName` must also be globally unique, and
   `NotificationEmail` must be an address you can confirm:

   ```sh
   aws cloudformation deploy \
     --template-file backend/aws/template.yaml \
     --stack-name frostsight \
     --region ap-south-1 \
     --capabilities CAPABILITY_IAM \
     --parameter-overrides \
       BucketName=YOUR_UNIQUE_EVENT_BUCKET \
       EnableBackendHosting=true \
       ArtifactBucket=YOUR_ARTIFACT_BUCKET \
       NotificationEmail=YOU@example.com
   ```

   Confirm the SNS subscription email. Save the stack outputs:
   `BucketName`, `TableName`, `TopicArn`, `BackendInstanceProfile`, and
   `ApiImageRepositoryUri`. The instance profile grants the API access only
   to event objects and event history, while the Lambda role handles indexing
   and notifications.

   ```sh
   aws cloudformation describe-stacks \
     --stack-name frostsight \
     --region ap-south-1 \
     --query 'Stacks[0].Outputs' \
     --output table
   ```

3. Build and push the API image from the repository root. Set `AWS_ACCOUNT_ID`
   to your account ID and use the exact ECR URI from the stack output:

   ```sh
   AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
   aws ecr get-login-password --region ap-south-1 \
     | docker login --username AWS --password-stdin \
       "${AWS_ACCOUNT_ID}.dkr.ecr.ap-south-1.amazonaws.com"
   docker buildx build --platform linux/amd64 \
     -t YOUR_ECR_REPOSITORY_URI:release-1 --push .
   ```

   The ECR tag is immutable; use a new tag for each image. Do not bake
   `ai_engine/models/yolov8n.pt` into the image. Provide trusted weights to
   the EC2 host under `/opt/frostsight/models`, or use
   `FROSTSIGHT_ENGINE_MODE=cv` if you intentionally want CV-only mode.
   The verified linux/amd64 image is about 10.5 GB as stored by Docker; allow
   at least 30 GB on the EC2 root volume for the image and runtime, with
   additional persistent storage for uploads and model weights.

4. Launch an EC2 instance with the stack's `BackendInstanceProfile` attached.
   Install Docker and the AWS CLI. The EC2 role can authenticate to ECR and
   access the event resources without static AWS keys. Pull the image, create
   a persistent data directory writable by container UID 10001, then run it
   bound to loopback. Replace the values with the stack outputs:

   ```sh
   AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
   aws ecr get-login-password --region ap-south-1 \
     | docker login --username AWS --password-stdin \
       "${AWS_ACCOUNT_ID}.dkr.ecr.ap-south-1.amazonaws.com"
   docker pull YOUR_ECR_REPOSITORY_URI:release-1
   sudo install -d -o 10001 -g 10001 /var/lib/frostsight
   sudo install -d /opt/frostsight/models
   docker run -d --name frostsight-api --restart unless-stopped \
     -p 127.0.0.1:8000:8000 \
     -v /var/lib/frostsight:/app/backend/.frostsight \
     -v /opt/frostsight/models:/app/ai_engine/models:ro \
     -e FROSTSIGHT_S3_BUCKET=YOUR_EVENT_BUCKET \
     -e FROSTSIGHT_DYNAMODB_TABLE=YOUR_TABLE_NAME \
     -e FROSTSIGHT_SNS_TOPIC_ARN=YOUR_TOPIC_ARN \
     -e FROSTSIGHT_AWS_REGION=ap-south-1 \
     -e FROSTSIGHT_ENVIRONMENT=production \
     -e FROSTSIGHT_CORS_ORIGINS=https://YOUR_AMPLIFY_DOMAIN \
     -e FROSTSIGHT_AI_MODEL=/app/ai_engine/models/yolov8n.pt \
     YOUR_ECR_REPOSITORY_URI:release-1
   ```

   The model mount is only needed in real mode and must contain the trusted
   `yolov8n.pt` weights. For CV-only mode, omit the model mount and AI model
   setting and add `-e FROSTSIGHT_ENGINE_MODE=cv`.

5. Put Nginx with HTTPS in front of the container (including WebSocket proxy
   support for `/ws/metrics`) and allow public ingress only on the HTTPS
   endpoint. Host the frontend repository in Amplify Hosting with build
   command `npm ci && npm run build`, artifact directory `dist`, and build
   environment variable `VITE_API_ORIGIN=https://YOUR_API_DOMAIN`. The
   frontend README documents this production API origin setting.

6. Verify `https://YOUR_API_DOMAIN/health`, then test an upload, event
   delivery, DynamoDB history and SNS email. A browser camera is not available
   to the EC2 backend; use uploaded video unless a camera is reachable by the
   EC2 host. Expect ongoing EC2, ECR, S3, DynamoDB, SNS, and data-transfer
   charges. Choose an instance with enough memory for the selected ML
   dependencies and model.

## Render deployment (backend + frontend, no AWS)

The root `render.yaml` configures a Render Blueprint to build
`./Dockerfile.render` using the repository root as context, run the web service
on the free plan, and select CV-only mode. In Render, choose **New → Blueprint
Instance**, connect the repository, and apply the Blueprint. The multi-stage
image builds the frontend and serves it from FastAPI, so `/api` and `/ws` use
the same origin. It has no AWS credentials or AWS resource configuration;
events and uploads use the local store.

The Render image uses `backend/requirements-render.txt` and defaults to
`FROSTSIGHT_ENGINE_MODE=cv`, so it excludes PyTorch/Ultralytics and does not
require YOLO weights. Object detections are disabled in this mode. For
persistence, attach a paid Render disk at `/var/data` and set
`FROSTSIGHT_UPLOAD_DIR=/var/data/uploads` and
`FROSTSIGHT_EVENT_DIR=/var/data/events`. Without a disk, Render's local
filesystem is ephemeral. For real AI detection, rebuild with the full
`backend/requirements.txt` instead of the CV-only dependency list, set
`FROSTSIGHT_ENGINE_MODE=real`, provide trusted YOLO weights on persistent
storage, and set `FROSTSIGHT_AI_MODEL` to their path.

## Checks

From the root run `python -m pytest backend/tests ai_engine/tests`. The test suite uses a
temporary video to exercise CV-only capture, snapshots and session isolation.
