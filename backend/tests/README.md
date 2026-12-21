# Backend verification

Run from the repository root after [installing dependencies](../../README.md#run-locally).

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m pytest backend/tests/test_notification_path.py backend/tests/test_delivery.py -q
```

[The test configuration](conftest.py) disables the configured event bucket and table for pytest. The [notification tests](test_notification_path.py) exercise the uploader and Lambda handler with mocked clients, including metadata ordering, severity and duplicate handling. The [outage test](test_delivery.py) checks that failures are retried and recorded.

For a separate live check, use the [verification procedure](../aws/README.md#verify-delivery). A confirmed high-severity test sends real email. [Recorded results](../../docs/aws-verification.md) include an independent inbox check.
