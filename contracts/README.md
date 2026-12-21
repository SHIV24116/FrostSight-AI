# FrostSight integration contracts

[Project overview](../README.md) · [Frame example](frame.json) · [History item](event.json)

The JSON files illustrate the core fields. See the [backend models](../backend/app/models.py) for the current schemas and [API routes](../backend/app/main.py) for runtime behavior. The Python boundaries below describe module responsibilities.

## Python boundaries

Member 3 supplies camera_id and a new session_id on each start. Use increasing frame_id within a session, source_ms from clip position or elapsed live capture time, and timestamp as UTC processing time in ISO 8601. Never time a recording by inference speed.

| Owner | Public call | Returns |
|---|---|---|
| 1 | CVPipeline.inference_frames(source, stride) | Iterator of (frame_id, source_ms, original). Source is a webcam index or resolved file path. Closing releases capture. |
| 1 | CVPipeline.process(original, mode) | Dictionary with enhanced, fog_level, method and warning |
| 2 | ai_engine.analyze(session_id, frame_id, original, enhanced, fog_level) | Dictionary with objects and all four count fields from frame.json |
| 2 | ai_engine.reset(session_id) | Release tracking state on stop or failure |
| 3 | Backend assembles frame.json | Merge identities, timestamps, CV metadata, AI result, state, processing fps and active_alerts. Keep pixel arrays out of JSON. |

The integrated backend can opt into native 360×640 portrait processing via `CVPipeline.inference_frames`. YOLO sees the unpadded image. Before publishing snapshots or metrics, the backend adds side margins and maps both sets of boxes to the same 640×360 canvas. The public capture default stays unchanged.

Both images are unannotated NumPy uint8 BGR arrays with matching shapes. The standard landscape shape is (360, 640, 3). Never mutate the original. For independent tests use two local arrays of that shape and the example metadata. No raw images are bundled.

| fog_level | Automatic method | warning |
|---|---|---|
| clear | none | null |
| light | clahe | null |
| moderate | dcp | null |
| dense | dcp_conservative | limited_visibility |
| unknown | none | insufficient_visibility |

Use auto initially. Optional manual modes none, clahe and dcp may override light and moderate only. Preserve warnings. Unknown covers unusable images. A disconnected device is offline.

## Detection evidence

Labels are person, bicycle, motorcycle, car, bus and truck. Each object has one or both views. A missing view is null. Boxes are [left, top, right, bottom] in source pixels from top left, exclusive right and bottom. Confidence is 0–1. track_id is a session-local integer or null when untracked.

1. Unknown overrides all evidence with insufficient_visibility (red), even if the object list is empty at frame level. Suppress pedestrian alerts.
2. Same-class one-to-one match with IoU above 0.5 gives consistent (green).
3. Enhanced-only on the current frame and at least four of the last five processed frames for that track gives persistent (yellow). Require a full five-frame window.
4. Other unmatched evidence is unstable (orange). Preserve original-only losses.

Count non-null views separately. Count consistent rows once. unverified_objects counts all other rows, including original-only. A match indicates agreement, never ground truth.

## Backend to React

One active source for the demo. Return JSON with HTTP 200 on success except MJPEG streams. Errors carry code and message strings with 400 for invalid input, 409 for session conflicts or 503 for unavailable devices.

| Request | Agreement |
|---|---|
| POST /api/upload | Multipart field file, return video_id string |
| POST /api/camera/start | JSON camera_id, mode and optional video_id. Omit video_id for configured webcam. Return session_id and state running. |
| POST /api/camera/stop | JSON session_id, return state idle |
| GET /api/status | Session state and engine mode with the latest metrics under `frame` when available. |
| WS /ws/metrics | Bare frame metrics without the status wrapper. Discard stale session IDs and out-of-order frames. |
| GET /api/stream/original and /api/stream/enhanced | MJPEG previews. Independent streams can drift. |
| GET /api/events?camera_id=CAM_01 | Newest first array of event.json items, empty array if none |
| GET /api/samples?session_id=...&after=... | Current-session samples for client-side analytics. |
| GET /api/events/{event_id}/{view}.jpg | Local event JPEG, with `original` or `enhanced` as the view. |

For exact comparisons use GET /api/frames/{session_id}/{frame_id}/{view}. Return JPEG for original or enhanced from a bounded cache, 404 when evicted. Fetch both for the same metrics record before drawing boxes. Pause freezes that pair locally. Snapshot saves the pair locally. Hide unsupported controls until connected. Build overview trends from session metrics and label the time window.

## Event rules

| event_type | Trigger | severity |
|---|---|---|
| LOW_VISIBILITY | Continuous dense for 10 s | high |
| DETERIORATION | Increase of at least two steps between consecutive known samples in clear, light, moderate, dense order | medium |
| UNCERTAIN_PERSON | Enhanced-only person becomes persistent | high |
| CAMERA_OBSTRUCTION | Continuous unknown with `blank_signal` quality for 10 s | high |
| VISIBILITY_RESTORED | Continuous clear for 30 s after degraded or unknown footage | low |

Fire once per episode. Rearm after condition clears and a default 60 s cooldown per camera and type. Reset continuity on gaps or restart. Unknown breaks severity comparisons. active_alerts lists ongoing triggered conditions, excluding recovery. The example starts dense at zero and the person has just appeared.

## AWS event delivery

The local API saves the event first. [The uploader](../backend/app/aws.py) puts `original.jpg` and `enhanced.jpg` under `events/{event_id}/` in private S3 before writing `metadata.json`. Metadata contains the [event fields](event.json) except `notification_status`, `original_url` and `enhanced_url`. It carries counts and location, not raw video.

[Lambda](../backend/aws/ingest.py) checks the ID against the object path, sets `camera_time` to `timestamp#event_id`, and adds `original_key`, `enhanced_key`, `expires_at` (Unix seconds) and `notification_status` to the DynamoDB item. The API returns event fields with local image paths or temporary signed links. DynamoDB-only fields stay internal.

| `notification_status` | Meaning |
| --- | --- |
| `pending` | Delivery or high-severity publication is pending. |
| `skipped` | Local-only operation, a lower severity, or no configured notification topic. |
| `sent` | SNS accepted the publication. Inbox receipt is a separate check. |
| `failed` | Upload retries were exhausted or a publication attempt failed. |

The SNS subject is `FrostSight <event_type>`. The JSON message contains event metadata, including the ID for correlation. Its status can still be `pending` because Lambda updates DynamoDB after publication. [Live verification results](../docs/aws-verification.md).

## Detection review extension

After tracking, the backend separates weaker candidates into `review_objects`.
Each has the usual object fields plus `review_reason` (weak_person_evidence,
weak_single_view or possible_foreground). Counts and consistency exclude
these candidates. Persistent enhanced-only people remain eligible for alerts.
Live Monitoring can display review boxes in purple. This list is per frame,
not a separate archive. Agreement between views is not accuracy.

Small vehicle candidates at 0.23 to 0.35 confidence need a recent same-class
box scoring at least 0.50 with overlap of 0.45 or more. Weak candidates cannot
renew their own support. Unknown visibility clears the vehicle anchors.

Session smoothing requires two consecutive dense readings, three other
readings or five when confidence is low. Unknown is immediate. Low light and
weak forest votes produce quality warnings when a stronger warning is absent.
The classifier does not identify precipitation type.


## Session metrics and alert timing

Uploaded videos use the sanitized upload filename for `source_name` and event
`location`. Live devices use `FROSTSIGHT_DEFAULT_LOCATION` (default `Live camera`).
An upload has its own cooldown in source milliseconds. Reconnecting a physical
camera preserves its wall-clock cooldown. Only a sustained near-black blank
signal can trigger a possible obstruction. Other unknown frames pause detection.

The status frame and WebSocket frame include `duration_ms`, `is_upload`,
`quality`, `confidence` (forest support for the displayed class),
`visibility_score` (expected ordinal clarity from 0 to 100), `timings_ms`,
`alert_states` and `totals`. The index is experimental and has no distance units.
The displayed label has temporal smoothing while the index uses current evidence.
Session totals include all processed frames and a five-second agreement window.
WebSocket `samples` includes skipped metrics through the displayed frame.
Merge by session and frame ID with REST history, retaining up to 3,600 points.

Optional `adaptive_sampling` on an upload can skip up to two additional samples
when playback is behind. It defaults to false to preserve repeatable comparisons.
Timing stages can overlap. For speed comparisons keep input, stride, sampling
mode and device fixed. Unknown frames skip YOLO and should be reported separately.
