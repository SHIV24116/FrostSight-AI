# Backend and AWS · aws

Plan s3_service.py, Lambda handlers and infrastructure definitions. Upload private events/{event_id}/original.jpg and enhanced.jpg before metadata.json. Trigger only on metadata.json. Validate, deduplicate by event ID, index DynamoDB by camera and timestamp, and send high severity through SNS. Track pending and sent states for retries. Return temporary snapshot links. Use scoped roles and keep secrets outside Git. Coordinate Amplify hosting with Member 4.

[Member 3 checklist](../README.md)
