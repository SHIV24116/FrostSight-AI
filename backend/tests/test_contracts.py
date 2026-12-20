from datetime import datetime, timezone

from app.events import EventRules
from app.models import FrameResult


def sample_frame(frame_id: int, source_ms: int, level: str = "dense") -> FrameResult:
    return FrameResult(
        camera_id="CAM_01", session_id="S01", frame_id=frame_id, source_ms=source_ms,
        timestamp=datetime.now(timezone.utc), fog_level=level,
        method="dcp_conservative" if level == "dense" else "none",
        warning="limited_visibility" if level == "dense" else None,
        original_objects=0, enhanced_objects=0, consistent_objects=0, unverified_objects=0,
        state="running", fps=10, objects=[],
    )


def test_low_visibility_fires_after_ten_source_seconds_once_per_episode():
    rules = EventRules()
    assert rules.evaluate(sample_frame(1, 0), "Gate") == []
    assert rules.evaluate(sample_frame(2, 5_000), "Gate") == []
    first = rules.evaluate(sample_frame(3, 10_000), "Gate")
    assert [event.event_type for event in first] == ["LOW_VISIBILITY"]
    assert rules.evaluate(sample_frame(4, 15_000), "Gate") == []


def test_timing_uses_source_time_across_sampling_rates():
    outcomes = []
    for step in (1000, 2500):
        rules = EventRules()
        emitted_at = None
        for n in range(20):
            events = rules.evaluate(sample_frame(n + 1, n * step), "Gate")
            if events:
                emitted_at = n * step
                break
        outcomes.append(emitted_at)
    assert outcomes == [10_000, 10_000]


def test_clear_gap_breaks_continuity():
    rules = EventRules()
    rules.evaluate(sample_frame(1, 0), "Gate")
    rules.evaluate(sample_frame(2, 6_000), "Gate")
    rules.evaluate(sample_frame(3, 7_000, "clear"), "Gate")
    resumed = rules.evaluate(sample_frame(4, 10_000), "Gate")
    assert all(event.event_type != "LOW_VISIBILITY" for event in resumed)


def test_unknown_visibility_suppresses_person_alerts():
    from app.models import FrameObject
    rules = EventRules()
    frame = sample_frame(1, 0, "unknown")
    frame = frame.model_copy(update={"objects": [FrameObject(label="person", track_id=1, enhanced={"box": (1, 1, 5, 5), "confidence": .9}, status="persistent")]})
    assert all(event.event_type != "UNCERTAIN_PERSON" for event in rules.evaluate(frame, "Gate"))


def test_recovery_uses_continuous_clear_source_time():
    rules = EventRules()
    rules.evaluate(sample_frame(1, 0, "dense"), "Gate")
    rules.evaluate(sample_frame(2, 10_000, "dense"), "Gate")
    assert rules.evaluate(sample_frame(3, 11_000, "clear"), "Gate") == []
    for frame_id, source_ms in enumerate(range(16_000, 41_000, 5_000), start=4):
        assert rules.evaluate(sample_frame(frame_id, source_ms, "clear"), "Gate") == []
    restored = rules.evaluate(sample_frame(9, 41_000, "clear"), "Gate")
    assert [event.event_type for event in restored] == ["VISIBILITY_RESTORED"]
    assert rules.active_alerts("S01") == []


def test_upload_cooldown_isolated_live_cooldown_persists():
    rules = EventRules()
    def play(session, upload):
        rules.reset(session, "CAM_01")
        for i in range(3):
            frame = sample_frame(i, i * 5000).model_copy(update={
                "session_id": session, "is_upload": upload})
            events = rules.evaluate(frame, "road.mp4")
            if i < 2:
                assert rules.progress["LOW_VISIBILITY"]["state"] == "pending"
        return events
    assert play("live1", False)
    assert play("upload1", True)
    assert play("upload2", True)
    assert not play("live2", False)
    assert rules.progress["LOW_VISIBILITY"]["state"] == "cooldown"


def test_dark_detail_does_not_imply_obstruction():
    for quality in ["underexposed", "low_contrast", "blank_signal", "overexposed"]:
        rules = EventRules()
        for i in range(3):
            frame = sample_frame(i, i * 5000, "unknown").model_copy(update={"quality": quality})
            events = rules.evaluate(frame, "road.mp4")
        assert bool(events) == (quality == "blank_signal")
        rules.evaluate(sample_frame(3, 11000, "light"), "road.mp4")
        if events:
            assert rules.progress["CAMERA_OBSTRUCTION"]["state"] == "resolved"
