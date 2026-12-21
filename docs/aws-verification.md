# AWS event delivery verification

[Project overview](../README.md) · [Setup and troubleshooting](../backend/aws/README.md) · [Demo timeline](demo-script.md)

The team tested the local backend against live AWS resources in Mumbai (`ap-south-1`). These synthetic events used test JPEGs. They tested delivery independently of the road-video replay and do not measure detector accuracy.

## What reached the inbox?

| Event ID | Input | DynamoDB status | Observation |
| --- | --- | --- | --- |
| `EVT_TEST_F9D63030` | `VISIBILITY_RESTORED` · clear · low | `skipped` | Lambda indexed the event and skipped publication. |
| `EVT_TEST_07194F6A` | `LOW_VISIBILITY` · dense · high | `sent` | One inbox message with subject `FrostSight LOW_VISIBILITY` matched the exact event ID. |

The SNS subscription was confirmed before the high-severity test. The team checked the inbox separately because `sent` means SNS accepted publication. The demo shows a summary of these results with account and recipient details omitted.

## Storage and retrieval checks

A separate test (`EVT_A47747BB58`) verified the following steps.

1. The local client wrote two synthetic JPEGs and metadata to the private bucket.
2. Lambda indexed the event with an expiry time. A DynamoDB scan and a camera-index query both returned it.
3. The local FastAPI history endpoint returned the record with signed links. Both signed reads matched the original test bytes. Anonymous reads returned HTTP 403.

The stack uses seven-day expiration settings, so these IDs may no longer appear in a later query. Cloud expiration does not delete local copies.

## Reproduce the checks

Use the [AWS guide](../backend/aws/README.md#verify-delivery) with your own private resources and a confirmed test recipient. The [offline tests](../backend/tests/README.md) use mocks for AWS. They do not send mail or prove inbox delivery.

The [public dashboard](https://frostsight-demo-01a28a71.s3.ap-south-1.amazonaws.com/index.html) serves an independent demonstration. Its sample events cannot trigger the pipeline.
