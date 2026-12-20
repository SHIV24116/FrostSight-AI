# FrostSight AI

**A second view of foggy roads, with the original always available for comparison.**

*Amazon Winter Hack · Computer vision, object detection and event monitoring*

A camera operator sees a pedestrian-shaped outline after enhancing a foggy road video. Was it visible in the original? Did it persist across frames? FrostSight puts both views side by side, matches detections and keeps uncertain candidates available for human review.

[Run locally](#run-locally) · [Try the demo](#try-the-demo) · [AWS integration](#where-aws-fits) · [Evaluation](#evaluation-and-limits)

## What the operator sees

- **Live Monitoring** pairs original and enhanced images from the same source frame. Switch between a slider and side-by-side views, pause a pair, or inspect detection confidence and track IDs.
- **Overview** shows the current fog label, pending and active alerts, session agreement and recent events. The dashboard also reports when the image is too dark to assess.
- **Event History** opens the two snapshots behind an alert and exports filtered records as CSV.
- **Analytics** plots visibility, object counts, processing speed and agreement over video time. It compares up to ten completed sessions observed in the current tab.

## Architecture

![Local video processing, FastAPI and React, with an optional S3, Lambda, DynamoDB and SNS event path](docs/architecture.svg)

[Full-resolution diagram for presentations](docs/architecture.png) · [Frame and event contracts](contracts/README.md)

| Module | Responsibility |
| --- | --- |
| [Computer vision](cv_engine/pipeline.py) | Sample frames, estimate fog with a Random Forest and select an enhancement strategy. |
| [AI engine](ai_engine/__init__.py) | Run YOLOv8n on usable views, match same-class boxes and track enhanced detections with ByteTrack. |
| [Backend and AWS](backend/app/pipeline.py) | Coordinate one session, evaluate alerts, store paired evidence and optionally deliver events to AWS. |
| [Frontend](frontend/src/App.jsx) | Render a React dashboard using FastAPI image endpoints, WebSocket metrics and REST history. |

### How decisions are made

| Visibility estimate | Automatic processing |
| --- | --- |
| Clear | Preserve the original |
| Light fog | Improve local contrast with CLAHE |
| Moderate fog | Apply Dark Channel Prior dehazing |
| Dense fog | Use conservative dehazing and flag limited visibility |
| Unknown | Preserve the frame, report the quality issue and skip object detection |

The detector looks for people, bicycles, motorcycles, cars, buses and trucks. Weak candidates can move to the purple review layer. They remain inspectable and are excluded from the displayed detection totals. **Agreement** is the share of counted objects matched across both views. Two views can agree on a mistake.

The [alert rules](backend/app/events.py) use source time. Ten continuous seconds of dense fog trigger a low-visibility event. A separate rule looks for a sustained near-black blank signal before reporting possible obstruction. Each upload has an independent cooldown. A live camera retains its cooldown across reconnects.

## Run locally

The integrated demo was tested on Windows with Python 3.15 and Node.js 24. Use a trusted checkout and trusted model files. The local workflow needs no AWS credentials.

**Terminal 1 · FastAPI** — start at the repository root in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

The [fog model](cv_engine/models/fog_v2.joblib) is included. The YOLOv8n weights are excluded from Git. Allow internet access on first startup or set `FROSTSIGHT_AI_MODEL` to an absolute path to trusted local `yolov8n.pt` weights before launching FastAPI. For visibility processing alone, set `$env:FROSTSIGHT_ENGINE_MODE = "cv"` before startup.

**Terminal 2 · React** — start at the repository root.

```powershell
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. The development proxy forwards API and WebSocket traffic to port 8000. Check [API status](http://127.0.0.1:8000/api/status) for `engine_mode` set to `real` and `state` set to `idle` before your first upload.

## Try the demo

1. Open **Live Monitoring → Choose video**. Select a road clip you have permission to use, keep **Auto enhancement** and click **Upload and start**. Leave adaptive sampling off for repeatable comparisons.
2. Switch to side-by-side view. Turn on **Show review candidates** and pause a frame to compare the same object across views. Pausing the display leaves processing running.
3. Open **Overview**. Watch the source timestamp, agreement and alert timer. A brief fog change may clear before an alert fires.
4. Open a recorded event to compare its snapshots. Stop the session before switching sources.

For a UI walkthrough without footage, select **Demo mode** in Settings. It uses illustrative stills and simulated data. See [image credits and licenses](frontend/public/demo/credits.txt).

## Where AWS fits

**The local pipeline works independently. The AWS delivery path has automated tests with mocked clients. Live deployment and email delivery remain unverified.**

For each qualifying event, FastAPI saves two JPEGs and metadata locally. With cloud delivery configured, the [AWS adapter](backend/app/aws.py) writes the two snapshots to private **Amazon S3**, then writes `metadata.json`. The full recording stays on the backend.

The metadata upload triggers [AWS Lambda](backend/aws/ingest.py). It validates the record, uses the event ID to handle retries in **Amazon DynamoDB**, and requests email through **Amazon SNS** for high-severity events. The API can retrieve cloud history and generate temporary snapshot links. Successful SNS publication alone does not confirm inbox delivery.

The [CloudFormation template](backend/aws/template.yaml) describes these resources. Before live use, review the IAM policies. The Lambda duplicate-event path needs `dynamodb:GetItem`, which the current template omits. The API needs scoped S3 write and snapshot read access plus DynamoDB scan and camera-index query access. Confirm the SNS subscription before testing. No cloud deployment is required for the local quick start.

## Evaluation and limits

- **Six road clips, 2,365 sampled frames per pass.** With a fixed stride of three, the optimized replay preserved counted detection boxes and fog labels on every compared frame. This is a regression check, not an accuracy benchmark.
- **A challenging night clip** produced 412 unknown frames out of 425. The quality check identified underexposure and avoided the previous obstruction alert. Detection pauses on these frames, so zero boxes do not establish an empty road.
- **Performance varies** with hardware, decoding and the selected enhancement. The visibility index is a relative model estimate from 0 to 100. It does not measure distance in metres.
- The footage lacks complete ground-truth annotations. This prototype supports operator review and should not guide driving or other safety-critical decisions.

### Verification

Run from the repository root after installing dependencies. The real-model smoke test requires the weights described above.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests ai_engine/tests -q
node --test frontend/tests/*.test.js
npm --prefix frontend run build
```

See the [training workflow](cv_engine/training/README.md) for grouped evaluation and optional calibration. Keep private footage, snapshots, credentials and local environment files out of the public repository.
