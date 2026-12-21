"""AWS event delivery boundary. Credentials are resolved by the standard AWS provider chain."""
import json
from .models import EventItem


class AwsEventService:
    def __init__(self, bucket: str, table: str, topic_arn: str | None = None, region: str = "ap-south-1", profile: str | None = None):
        self.bucket, self.table, self.topic_arn, self.region = bucket, table, topic_arn, region
        self.profile = profile

    def _sdk(self):
        import boto3
        # Resolve inside the worker, so a missing local profile can't prevent startup.
        return boto3.Session(profile_name=self.profile) if self.profile else boto3

    def deliver(self, event: EventItem, original: bytes, enhanced: bytes) -> EventItem:
        s3 = self._sdk().client("s3", region_name=self.region)
        prefix = f"events/{event.event_id}"
        s3.put_object(Bucket=self.bucket, Key=f"{prefix}/original.jpg", Body=original, ContentType="image/jpeg", ServerSideEncryption="AES256")
        s3.put_object(Bucket=self.bucket, Key=f"{prefix}/enhanced.jpg", Body=enhanced, ContentType="image/jpeg", ServerSideEncryption="AES256")
        # Metadata is written last so it is the only S3 notification trigger.
        metadata = event.model_dump(exclude={"notification_status", "original_url", "enhanced_url"}, mode="json")
        s3.put_object(Bucket=self.bucket, Key=f"{prefix}/metadata.json", Body=json.dumps(metadata).encode(), ContentType="application/json", ServerSideEncryption="AES256")
        return event.model_copy(update={"notification_status": "pending"})

    def signed_snapshot_urls(self, event_id: str, expires: int = 900) -> tuple[str, str]:
        client = self._sdk().client("s3", region_name=self.region)
        prefix = f"events/{event_id}"
        return tuple(client.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": f"{prefix}/{view}.jpg"}, ExpiresIn=expires) for view in ("original", "enhanced"))

    def list_events(self, camera_id: str | None = None) -> list[dict]:
        from boto3.dynamodb.conditions import Key
        table = self._sdk().resource("dynamodb", region_name=self.region).Table(self.table)
        items, cursor = [], None
        while True:
            options = {"ExclusiveStartKey": cursor} if cursor else {}
            if camera_id:
                result = table.query(IndexName="camera-time-index", KeyConditionExpression=Key("camera_id").eq(camera_id), ScanIndexForward=False, **options)
            else:
                result = table.scan(**options)
            items.extend(result.get("Items", []))
            cursor = result.get("LastEvaluatedKey")
            if not cursor: break
        return sorted(items, key=lambda item: item.get("timestamp", ""), reverse=True)

