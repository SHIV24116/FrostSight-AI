# FrostSight AI demo walkthrough

**Runtime 2 min 40 s** · [Captions](demo-captions.srt) · [Architecture](architecture.svg) · [AWS test evidence](aws-verification.md)

The narration below follows the final Winter Hack edit. The road scenes are edited recordings of the local application. The AWS segment uses two separate synthetic test events. The [hosted demo](https://frostsight-demo-01a28a71.s3.ap-south-1.amazonaws.com/index.html) runs on sample data.

## 0:00 · The problem

Open with a road replay and a wipe between views.

> Can you make out the vehicle ahead? Watch the lane markings as we cut through the fog. We built FrostSight AI to help traffic operators check what a roadside camera sees in poor visibility.

## 0:14 · Video upload and enhancement

Select a local recording. Compare the original and enhanced frames.

> In our local app, I select a road video, leave enhancement on automatic, and start processing. A random forest estimates fog severity. Our OpenCV pipeline enhances the right side and preserves the original on the left. Light fog calls for local contrast adjustment. Here, dense fog calls for conservative Dark Channel Prior dehazing.

## 0:40 · Detection and review

Follow green matches, then inspect the purple candidate on frame 300.

> Watch the green boxes. YOLOv8 detects road users in both views. ByteTrack follows them across frames. Let's pause at ten seconds. Both vehicles match. But that purple box at the bottom appears only after enhancement. We keep that candidate for review and exclude it from the count. Enhancement can create misleading shapes.

## 1:05 · Event timing and analytics

Show the timer and snapshots from a separate local replay. Cloud notifications were off for this recording.

> On a second recording, watch the blue timer. A brief change in visibility won't trigger a sustained fog alert. Fifteen seconds in, dense fog has lasted ten seconds. A new event appears. Opening it brings back both snapshots. Analytics shows when visibility changed. Here, dense fog accounts for nearly ninety percent of the sampled frames.

## 1:31 · What we learned

Show the underexposed frame and paused detector.

> Testing six videos taught us when to stop. This scene is too dark. Detection pauses. Zero boxes here don't mean an empty road.

## 1:41 · Local architecture

Trace the React dashboard, FastAPI, OpenCV and AI engines.

> Our React dashboard talks to a Python server through FastAPI. Both vision engines run locally, so the full recording stays on site.

## 1:51 · AWS architecture

Distinguish the public demo from private event storage. Follow the two Lambda outputs.

> Amazon S3 hosts our public demo with sample data. The local app sends event snapshots and metadata to a separate private bucket. The metadata triggers AWS Lambda. It indexes events in DynamoDB and publishes high-severity alerts through Amazon SNS.

## 2:13 · Live AWS verification

Show the two synthetic records, then the matching inbox event ID. These are results summaries with private details omitted.

> These are real database results from two synthetic tests. The low-severity event skipped email. Dense fog triggered a notification. We checked the inbox separately. The email carried the same event ID as the database record, confirming delivery.

## 2:31 · Closing comparison

Finish with the paired footage and repository link.

> With FrostSight, operators can spot a change, compare the evidence, and decide what needs a closer look.
