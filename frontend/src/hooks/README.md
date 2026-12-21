# Session hooks

[useMonitor](useMonitor.js) manages API status, WebSocket updates, event history and demo data. It keeps current-session events separate from historical records. New event indicators do not confirm SNS delivery.

[useFramePair](useFramePair.js) retrieves matched views for the displayed session and frame. The hosted sample dashboard runs without a FastAPI connection.

[Dashboard setup](../../README.md)
