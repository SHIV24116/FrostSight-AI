# Dashboard checks

Run `node --test tests/*.test.js` and `npm run build` from `frontend/`. [Data tests](data.test.js) and [session tests](session.test.js) run locally.

For the [public build](../README.md#rebuild-the-public-s3-demo), verify that all four pages reload using hash routes, the demo badge remains visible and no local API or WebSocket requests occur. For API mode, compare the event ID and notification status with the [backend response](../../contracts/README.md#aws-event-delivery). Check local and signed snapshot links separately.
