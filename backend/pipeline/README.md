# Backend and AWS · pipeline

Plan pipeline.py. Create one session per start, call capture → process → analyze in order and publish a single immutable result per sampled frame. Encode each view once for all clients. Bound the live queue, release resources on stop and clear stale state after failure.

[Member 3 checklist](../README.md)
