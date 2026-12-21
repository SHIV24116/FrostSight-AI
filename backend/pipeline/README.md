# Session pipeline

[SessionPipeline](../app/pipeline.py) coordinates capture, enhancement, object detection and alert evaluation. The local dashboard receives frame metrics over WebSocket and fetches the paired images by session and frame ID.

Each emitted event is saved to disk. With [AWS delivery](../aws/README.md) configured, a background task uploads both snapshots and metadata with the same event ID. It retries failed uploads without blocking capture. Stopping the process can interrupt pending deliveries. The full video stays local.

[Backend setup](../README.md)
