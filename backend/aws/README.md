# Connect the local backend to AWS

[Local setup](../README.md) · [Verification record](../../docs/aws-verification.md) · [Architecture](../../docs/architecture.svg)

The Mumbai deployment uses two independent S3 buckets. The [public dashboard](../../frontend/README.md) contains only static demo assets. The event stack uses a **private** bucket with all four S3 public access blocks enabled. Never use the public bucket as the backend destination.

Skip provisioning if you already have the event stack. To run offline, leave the bucket and table unset.

## What runs where

| Component | Responsibility |
| --- | --- |
| [FastAPI and Boto3](../app/aws.py) | Upload the two locally saved images before metadata, read event history and sign temporary image links. |
| Private Amazon S3 | Store `events/{event_id}/original.jpg`, `enhanced.jpg` and `metadata.json` in the same event directory. Only metadata PUTs trigger ingestion. |
| [AWS Lambda](ingest.py) | Validate the metadata and object path, index the event and publish eligible alerts. |
| Amazon DynamoDB | Key records by `event_id`. The `camera-time-index` uses `camera_id` and `camera_time` (timestamp plus event ID). |
| Amazon SNS | Publish high-severity event metadata to an encrypted topic when the stack has a notification address. Confirm the email subscription to receive messages. |
| Amazon CloudWatch Logs | Retain Lambda execution logs for seven days. Inspect errors when a record or notification is missing. |
| AWS IAM | Separate the local client's permissions from the Lambda execution role. |

## Provision a new event stack

The [template](template.yaml) provisions the private event path only. The team deployed it as `FrostSight-Events` and managed the restricted client separately in `FrostSight-LocalClient`. It does not create the public website, local client credentials or an inference server. Review your account plan, credits and regional service availability before deploying. Service usage can consume credits. The template does not set a spending cap.

1. From the repository root, generate a standalone template. The [renderer](render_stack.py) embeds the current Python handler as `index.handler`, so you do not need a separate artifact bucket.

   ```powershell
   .\.venv\Scripts\python.exe -c "from pathlib import Path; from backend.aws.render_stack import render; Path('backend/.frostsight').mkdir(exist_ok=True); Path('backend/.frostsight/events.yaml').write_text(render(), encoding='utf-8')"
   ```

2. In CloudFormation, select the intended region, choose **Create stack**, and upload `backend/.frostsight/events.yaml`. The team used `ap-south-1` and stack name `FrostSight-Events`.
3. Set `BucketName` to a globally unique name for a new private bucket. Leave `NotificationEmail` empty for storage only, or provide an approved recipient. Review the IAM role and the change preview before submitting.
4. Wait for `CREATE_COMPLETE`. Record the `BucketName`, `TableName` and `TopicArn` outputs. Confirm the SNS subscription from the recipient inbox and check that SNS shows **Confirmed**.
5. To enable email later, update the existing stack using its current template. Keep the bucket name, change only `NotificationEmail`, review the changes, and confirm the new subscription. Lambda receives the topic ARN from CloudFormation. Setting a topic ARN on FastAPI alone cannot enable email.

For packaged deployments, the unrendered template expects `ArtifactBucket` with `frostsight/backend-aws.zip` in the same region. Package `ingest.py` at the ZIP root. The packaged handler is `ingest.handler`. Choose one deployment method.

## Connect the local backend

Use a dedicated AWS profile or workload role. The local application needs only the following permissions on the event stack resources.

| Resource | Permissions |
| --- | --- |
| Three private event object paths under `events/EVT_*/` | `s3:PutObject`, `s3:GetObject` for the two JPEGs and metadata |
| Event table | `dynamodb:Scan` |
| Table index `camera-time-index` | `dynamodb:Query` |

The client needs no access to the demo bucket, no object deletion and no SNS publish permission. Use HTTPS. The Lambda role has separate metadata read, table read/write, SNS, encryption and logging permissions defined in the template.

Keep credentials in the AWS profile store outside Git. Never put access keys in Vite variables, screenshots or deployment examples. Copy [the example](../.env.example) to `backend/.env` on a fresh checkout. Preserve any existing settings. Fill in your actual private stack outputs.

```dotenv
FROSTSIGHT_AWS_REGION=ap-south-1
FROSTSIGHT_AWS_PROFILE=frostsight-local
FROSTSIGHT_S3_BUCKET=<BucketName output>
FROSTSIGHT_DYNAMODB_TABLE=<TableName output>
```

Omit the profile setting to use the SDK's default credential chain. Restart FastAPI after changing settings. A new clone has cloud delivery disabled. To disable an existing integration, clear the bucket and table in both the file and any overriding shell environment, then restart. This does not remove existing data or infrastructure.

## Verify delivery

Use a test clip you can share with the configured AWS account. The original and enhanced JPEGs can contain identifying details. Metadata includes the camera ID and location, which can be the upload filename. High-severity SNS messages include event metadata. Keep the full recording and private links out of public submissions.

1. Start the [local app](../../README.md#run-locally) in API mode. Choose a test camera ID and process a clip. Ten continuous seconds classified as dense trigger `LOW_VISIBILITY`. A high-severity event can send a real email.
2. Open **Event History** and copy the event ID. Check the matching private S3 directory for all three files. Check CloudWatch log group `/aws/lambda/<stack-name>-ingest` for invocation errors.
3. Inspect the DynamoDB item and the API response. This PowerShell example displays only safe status fields.

   ```powershell
   $events = Invoke-RestMethod 'http://127.0.0.1:8000/api/events?camera_id=CAM_01'
   $events | Select-Object event_id, event_type, severity, notification_status
   ```

4. Match the ID in the email body to the record. The subject follows `FrostSight <event_type>`. The application bell reflects events independently of email. See the [completed synthetic tests](../../docs/aws-verification.md).

| Status | Meaning and next step |
| --- | --- |
| `pending` | Delivery or publication is outstanding. Refresh history and inspect the Lambda logs if it persists. |
| `skipped` | Cloud delivery is off, severity is below high, or Lambda has no configured topic. |
| `sent` | SNS accepted the publish request. Verify the recipient separately. |
| `failed` | Local upload retries were exhausted or SNS publication failed. Check the backend and Lambda logs. |

Local storage happens first. The backend makes up to three asynchronous delivery attempts. Failed uploads have no durable replay queue. Lambda uses conditional inserts and checks the existing status on retries. A duplicate database record is prevented, but a retry after publication can still send a duplicate message. History can briefly lag behind the local event.

## Retention and cleanup

S3 lifecycle and DynamoDB TTL target seven days. Expiration is asynchronous. The backend retains local recordings and event files separately in `backend/.frostsight/`. Cloud-only snapshot URLs last up to 15 minutes. Treat them as private bearer links and refresh history when they expire.

When retiring the deployment, stop delivery, revoke the dedicated client credential, and review retained data before removing resources. CloudFormation cannot delete a nonempty S3 bucket. Manage the public demo and any separate client IAM stack independently.
