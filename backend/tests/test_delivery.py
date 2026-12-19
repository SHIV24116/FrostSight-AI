import asyncio
from datetime import datetime, timezone

from app.models import EventItem
from app.pipeline import SessionPipeline
from app.store import LocalEventStore, MediaCache


def test_aws_outage_is_retried_and_recorded_without_blocking_event_loop(tmp_path, monkeypatch):
    class UnavailableDelivery:
        attempts = 0

        def deliver(self, event, original, enhanced):
            self.attempts += 1
            raise RuntimeError("simulated AWS outage")

    async def no_delay(_seconds):
        return None

    monkeypatch.setattr("app.pipeline.asyncio.sleep", no_delay)
    store = LocalEventStore(tmp_path)
    event = EventItem(
        camera_id="CAM_01", session_id="S_01", frame_id=1, source_ms=1000,
        timestamp=datetime.now(timezone.utc), original_objects=0, enhanced_objects=0,
        consistent_objects=0, unverified_objects=0, fog_level="dense", event_id="EVT_TEST1234",
        location="Gate", event_type="LOW_VISIBILITY", severity="high", notification_status="pending",
    )
    store.put(event, b"original", b"enhanced")
    delivery = UnavailableDelivery()
    pipeline = SessionPipeline(store, MediaCache(), "Gate", delivery=delivery)
    asyncio.run(pipeline._deliver(event, b"original", b"enhanced"))
    assert delivery.attempts == 3
    assert store.get(event.event_id).notification_status == "failed"
