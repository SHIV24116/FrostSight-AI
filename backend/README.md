# Member 3 · Backend and AWS

Connect both Python engines to React. Start with fake engine returns and a local event store. Own integration, runtime configuration and the combined Python dependency lock.

Read the [team plan](../README.md) and [v1 interfaces](../contracts/README.md) first. Work through these folders in order and add tests as you go.

- [pipeline](pipeline/README.md) — Plan pipeline.py.
- [api](api/README.md) — Plan FastAPI routes, request schemas and WebSocket handlers from the shared contract.
- [events](events/README.md) — Plan rules.py.
- [aws](aws/README.md) — Plan s3_service.py, Lambda handlers and infrastructure definitions.
- [tests](tests/README.md) — Replay timed fake results at two sampling rates.

Before integration, document your setup, dependency versions, test command and a sample result here. Keep module-specific dependencies in this folder.
