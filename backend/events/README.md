# Event rules and evidence

[EventRules](../app/events.py) evaluates source timestamps. [LocalEventStore](../app/store.py) saves both views and metadata before AWS delivery starts.

The [event contract](../../contracts/README.md#event-rules) defines triggers and severities. All emitted events can enter private S3 and DynamoDB. Only high-severity events qualify for SNS publication. The dashboard can show events even when email is disabled.

[Trace delivery by event ID](../aws/README.md#verify-delivery)
