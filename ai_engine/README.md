# AI engine

The engine supplies detection evidence to the local backend. `ai_engine.analyze(session_id, frame_id, original, enhanced, fog_level)` returns `objects` and the four count fields from [frame.json](../contracts/frame.json). `ai_engine.reset(session_id)` releases tracking state. Both images are read-only uint8 BGR arrays; the engine never mutates them or returns pixels.

Inference runs locally. The [event rules](../backend/app/events.py) can turn a persistent enhanced-only person into a high-severity event. Only the [backend](../backend/aws/README.md) handles AWS delivery. The detector needs no cloud credentials.

## Modules

- [detection](detection/detector.py) — YOLOv8n on both views, identical settings, letterbox undone and boxes clipped to source pixels. COCO IDs 0, 1, 2, 3, 5, 7 only.
- [matching](matching/matching.py) — same-class greedy IoU matching above 0.5; ties break by input index; each box used once.
- [tracking](tracking/tracker.py) — ByteTrack per session on enhanced frames. Persistence needs four of the last five processed frames and always the current frame.
- [uncertainty](uncertainty/evidence.py) — statuses and counts. `unknown` overrides every row with `insufficient_visibility`.
- [tests](tests/README.md) — matching, evidence, tracking, detection geometry and the public API.

## Setup

The integrated backend runs CV and AI in the same Python process. From the
repository root, activate the shared virtual environment and follow the
[backend setup](../backend/README.md). Use `ai_engine/requirements.txt` only
for isolated AI development.

The default detector uses `ai_engine/models/yolov8n.pt`. This file is ignored
by Git. Ultralytics can download the weights on first startup. For an offline
demo, prepare the file before disconnecting or set `FROSTSIGHT_AI_MODEL` to
an absolute path to trusted local YOLOv8n weights. The backend defaults to
`FROSTSIGHT_ENGINE_MODE=real`.

## Test command

From the repository root:

```bash
python -m pytest ai_engine/tests
```

The suite stubs the detector for deterministic contract checks; the real model is exercised by a smoke run below.

## Sample result

Four people in the Ultralytics `bus.jpg` scene resized to 640×360, through `analyze` with identical original and enhanced frames and `fog_level="clear"`:

```json
{
  "objects": [
    {"label": "person", "track_id": 1, "original": {"box": [42, 122, 175, 300], "confidence": 0.81},
     "enhanced": {"box": [42, 122, 175, 300], "confidence": 0.81}, "status": "consistent"}
  ],
  "original_objects": 4,
  "enhanced_objects": 4,
  "consistent_objects": 4,
  "unverified_objects": 0
}
```

First detection pays the one-time model load (about 4 s here); later frames take about 0.15 s for both views on this machine. Warm the model with `ai_engine.warmup()` before a live session if the first frame must not stall.
