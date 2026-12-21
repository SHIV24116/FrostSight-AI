# Dashboard data sources

[api.js](api.js) calls FastAPI over HTTP and WebSocket. `asset()` resolves relative snapshot paths against the API origin and preserves signed S3 URLs. Avoid storing or logging signed links. The browser needs no AWS SDK credentials.

[data.js](data.js) supplies demo data. [session.js](session.js) supports session calculations. [useMonitor](../hooks/useMonitor.js) keeps the public demo separate from live requests.

[Build and connection settings](../../README.md)
