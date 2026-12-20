"""Exercise the actual uploader and Lambda without contacting AWS."""
import json
from io import BytesIO
from unittest.mock import Mock
from datetime import datetime, timezone
import boto3
import pytest
from botocore.exceptions import ClientError
from app.aws import AwsEventService
from app.models import EventItem
from aws import ingest


@pytest.mark.parametrize("severity", ["high", "medium"])
def test_snapshot_to_sns(monkeypatch, severity):
    s3, sns, table = Mock(), Mock(), Mock()
    monkeypatch.setenv("EVENT_TABLE", "test")
    monkeypatch.setenv("SNS_TOPIC_ARN", "test-topic")
    monkeypatch.setattr(boto3, "client", lambda name, **kw: {"s3":s3, "sns":sns}[name])
    monkeypatch.setattr(boto3, "resource", lambda name: Mock(Table=lambda _: table))
    event = EventItem(camera_id="test", session_id="s", frame_id=0, source_ms=0,
        timestamp=datetime.now(timezone.utc), fog_level="dense", event_id="EVT_TEST",
        original_objects=0, enhanced_objects=0, consistent_objects=0, unverified_objects=0,
        location="test", event_type="LOW_VISIBILITY" if severity=="high" else "DETERIORATION",
        severity=severity)
    AwsEventService("test-bucket","test").deliver(event,b"before",b"after")
    keys = [call.kwargs["Key"] for call in s3.put_object.call_args_list]
    assert keys == ["events/EVT_TEST/" + f for f in ("original.jpg","enhanced.jpg","metadata.json")]
    body = s3.put_object.call_args.kwargs["Body"]
    s3.get_object.side_effect = lambda **kw: {"Body": BytesIO(body)}
    trigger = {"Records":[{"s3":{"bucket":{"name":"test-bucket"},"object":{"key":keys[-1]}}}]}
    ingest.handler(trigger,None)
    table.put_item.side_effect = ClientError({"Error":{"Code":"ConditionalCheckFailedException"}}, "PutItem")
    table.get_item.return_value = {"Item":{"notification_status":"sent"}}
    ingest.handler(trigger,None)
    assert sns.publish.call_count == int(severity=="high")
    if severity=="high":
        assert json.loads(sns.publish.call_args.kwargs["Message"])["event_id"] == "EVT_TEST"
        assert table.update_item.call_args.kwargs["ExpressionAttributeValues"][":status"] == "sent"
