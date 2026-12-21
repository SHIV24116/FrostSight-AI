"""S3 metadata trigger: idempotently index an event and request high-severity email."""
import json
import os
import time
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError


def _validate_event(item):
    required = {
        "camera_id", "session_id", "frame_id", "source_ms", "timestamp", "original_objects",
        "enhanced_objects", "consistent_objects", "unverified_objects", "fog_level", "event_id",
        "location", "event_type", "severity",
    }
    if not required.issubset(item):
        raise ValueError("event metadata is missing required contract fields")
    if item["severity"] not in {"low", "medium", "high"}:
        raise ValueError("invalid event severity")
    if item["event_type"] not in {"LOW_VISIBILITY", "DETERIORATION", "UNCERTAIN_PERSON", "CAMERA_OBSTRUCTION", "VISIBILITY_RESTORED"}:
        raise ValueError("invalid event type")
    if not isinstance(item["event_id"], str) or not item["event_id"].startswith("EVT_"):
        raise ValueError("invalid event id")


def handler(event, context):
    table = boto3.resource("dynamodb").Table(os.environ["EVENT_TABLE"])
    sns = boto3.client("sns")
    results = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        if not key.startswith("events/") or not key.endswith("/metadata.json"):
            continue
        item = json.loads(boto3.client("s3").get_object(Bucket=bucket, Key=key)["Body"].read())
        _validate_event(item)
        event_id = item["event_id"]
        if key != f"events/{event_id}/metadata.json":
            raise ValueError("event id does not match object path")
        item["expires_at"] = int(time.time()) + 7 * 86400
        item["camera_time"] = f"{item['timestamp']}#{event_id}"
        high_notice = item.get("severity") == "high" and bool(os.environ.get("SNS_TOPIC_ARN"))
        item.update(notification_status="pending" if high_notice else "skipped", original_key=f"events/{event_id}/original.jpg", enhanced_key=f"events/{event_id}/enhanced.jpg")
        try:
            table.put_item(Item=item, ConditionExpression="attribute_not_exists(event_id)")
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                existing = table.get_item(Key={"event_id": event_id}, ConsistentRead=True).get("Item", {})
                if not high_notice or existing.get("notification_status") == "sent":
                    results.append({"event_id": event_id, "status": "duplicate"})
                    continue
                item["notification_status"] = "pending"
            else:
                raise
        if high_notice:
            try:
                sns.publish(TopicArn=os.environ["SNS_TOPIC_ARN"], Subject=f"FrostSight {item['event_type']}", Message=json.dumps(item))
                table.update_item(Key={"event_id": event_id}, UpdateExpression="SET notification_status=:status", ExpressionAttributeValues={":status": "sent"})
            except Exception:
                table.update_item(Key={"event_id": event_id}, UpdateExpression="SET notification_status=:status", ExpressionAttributeValues={":status": "failed"})
                raise
        results.append({"event_id": event_id, "status": "recorded"})
    return {"processed": results}
