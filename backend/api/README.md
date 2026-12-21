# FastAPI interface

[Routes](../app/main.py) · [Schemas](../app/models.py) · [Shared contract](../../contracts/README.md)

The local API accepts video uploads, runs one camera session, streams metrics and serves matched JPEG pairs. The public S3 demo has no connection to these routes.

`GET /api/events` merges local records with DynamoDB results, newest first. For one camera, pass `?camera_id=CAM_01`. Local records use relative snapshot paths. Cloud-only records use expiring signed URLs. Refresh history to renew links. Avoid logging URLs or exposing this single-session API publicly.

[Backend setup](../README.md) · [AWS configuration](../aws/README.md)
