# FrostSight AI | Amazon Winter Hack

**One-line pitch**

FrostSight helps road camera operators inspect what fog enhancement reveals and where an object detection still needs a second look.

## Submission write-up

**The problem**

Fog can hide pedestrians and vehicles from roadside cameras. Increasing contrast can also make a reflection or roadside marker look like an object. Operators need a way to check what changed before acting on an alert.

**What we built**

FrostSight pairs each original frame with an enhanced view. A Random Forest estimates fog severity and selects local contrast enhancement or dehazing. YOLOv8n detects road users in usable views. We match boxes across the pair, track objects over time and flag weak evidence for review. The React dashboard shows both images, the video timestamp and the evidence behind each alert.

In one test, the detector proposed a pedestrian in both views. FrostSight still flagged the weak evidence for review. On severely underexposed frames, the system reports unknown visibility and pauses detection.

**Where AWS fits**

FastAPI saves events locally. Our optional AWS integration sends paired snapshots and metadata to Amazon S3 while the video stays on the backend. A metadata upload triggers AWS Lambda to index the event in Amazon DynamoDB and request high-severity email alerts through Amazon SNS. We tested the integration with mocked AWS clients. Live deployment and email delivery remain unverified.

## Repository

[github.com/SHIV24116/FrostSight-AI](https://github.com/SHIV24116/FrostSight-AI)
