# FrostSight AI · Amazon Winter Hack

[Public dashboard](https://frostsight-demo-01a28a71.s3.ap-south-1.amazonaws.com/index.html) · [Source code](https://github.com/SHIV24116/FrostSight-AI) · [Video walkthrough](demo-script.md) · [AWS verification](aws-verification.md)

## What does your project do?

Fog can hide road users, and enhancing a frame can make a reflection look like a vehicle. FrostSight AI helps traffic and security operators check what a camera sees by comparing original footage with an enhanced view at the same timestamp.

A Random Forest estimates fog severity. OpenCV adjusts contrast or applies Dark Channel Prior dehazing. YOLOv8n detects road users in both views, and ByteTrack follows movement over time. Weak detections remain available for review outside the displayed totals. When the image is too dark to assess, detection pauses.

The React dashboard shows paired evidence, fog trends and alert history. After ten continuous seconds of dense fog, the backend records an event. Operators can revisit both snapshots and receive high-severity alerts by email.

## How did you use AWS?

**Open-source tools.** Our Python backend uses Boto3 to upload event evidence, query DynamoDB and generate temporary snapshot links. The full recording stays on the local machine.

**AWS services.** Amazon S3 serves a public React demo with sample imagery and simulated metrics. A separate private S3 bucket stores real event evidence. The final metadata upload triggers AWS Lambda, which validates the record, indexes it in Amazon DynamoDB and publishes high-severity alerts through Amazon SNS. AWS IAM separates application and Lambda permissions. Amazon CloudWatch Logs captures Lambda execution logs. AWS CloudFormation provisions the event stack.

**What we verified.** We ran two synthetic events through the deployed pipeline in Mumbai. Lambda indexed both. The low-severity event skipped email. The dense-fog alert reached the subscribed inbox, where we matched the event ID to DynamoDB. Both signed image links worked in a separate storage test, and anonymous requests returned HTTP 403.

## Deployed link

https://frostsight-demo-01a28a71.s3.ap-south-1.amazonaws.com/index.html

The public link is a sample dashboard. The video shows the local application processing real footage and summarizes the separate live AWS tests. The project supports operator review and does not establish whether a road is safe.
