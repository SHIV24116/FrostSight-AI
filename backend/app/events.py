from dataclasses import dataclass, field
from uuid import uuid4
from .models import EventItem, FrameResult


@dataclass
class _Condition:
    started_at: int | None = None
    fired_at: int | None = None


@dataclass
class EventRules:
    cooldown_ms: int = 60_000
    _states: dict[tuple[str, str], _Condition] = field(default_factory=dict)
    _last_source_ms: dict[str, int] = field(default_factory=dict)
    _last_level: dict[str, str] = field(default_factory=dict)
    _last_fired: dict[tuple[str, str], float] = field(default_factory=dict)
    _degraded_since_clear: set[str] = field(default_factory=set)

    def reset(self, session_id: str, camera_id: str | None = None) -> None:
        for key in [key for key in self._states if key[0] == session_id]:
            del self._states[key]
        if camera_id:
            self._last_source_ms.pop(camera_id, None)
            self._last_level.pop(camera_id, None)
            self._degraded_since_clear.discard(camera_id)

    def evaluate(self, frame: FrameResult, location: str) -> list[EventItem]:
        previous_ms = self._last_source_ms.get(frame.camera_id)
        if previous_ms is not None and frame.source_ms <= previous_ms:
            return []
        if previous_ms is not None and frame.source_ms - previous_ms > 5000:
            self._last_level.pop(frame.camera_id, None)
            for key in [key for key in self._states if key[0] == frame.session_id]:
                self._states.pop(key, None)
        self._last_source_ms[frame.camera_id] = frame.source_ms
        level = frame.fog_level
        candidates: list[tuple[str, str, int]] = []
        if level == "dense": candidates.append(("LOW_VISIBILITY", "high", 10_000))
        if level == "unknown": candidates.append(("CAMERA_OBSTRUCTION", "high", 10_000))
        if level != "unknown" and any(o.label == "person" and o.status == "persistent" for o in frame.objects):
            candidates.append(("UNCERTAIN_PERSON", "high", 0))
        order = {"clear": 0, "light": 1, "moderate": 2, "dense": 3}
        previous = self._last_level.get(frame.camera_id)
        if previous in order and level in order and order[level] - order[previous] >= 2:
            candidates.append(("DETERIORATION", "medium", 0))
        if level in {"dense", "moderate", "light", "unknown"}:
            self._degraded_since_clear.add(frame.camera_id)
        if level == "clear" and frame.camera_id in self._degraded_since_clear:
            candidates.append(("VISIBILITY_RESTORED", "low", 30_000))
        self._last_level[frame.camera_id] = level
        emitted: list[EventItem] = []
        event_types = {item[0] for item in candidates}
        for key in [key for key in self._states if key[0] == frame.session_id and key[1] not in event_types]:
            self._states.pop(key, None)
        for event_type, severity, duration in candidates:
            key = (frame.session_id, event_type)
            state = self._states.setdefault(key, _Condition())
            if state.started_at is None: state.started_at = frame.source_ms
            if frame.source_ms - state.started_at < duration: continue
            camera_key = (frame.camera_id, event_type)
            if state.fired_at is not None: continue
            now = frame.timestamp.timestamp()
            if (now - self._last_fired.get(camera_key, 0)) * 1000 < self.cooldown_ms: continue
            state.fired_at = frame.source_ms
            self._last_fired[camera_key] = now
            if event_type == "VISIBILITY_RESTORED": self._degraded_since_clear.discard(frame.camera_id)
            emitted.append(EventItem(camera_id=frame.camera_id, session_id=frame.session_id, frame_id=frame.frame_id,
                source_ms=frame.source_ms, timestamp=frame.timestamp, original_objects=frame.original_objects,
                enhanced_objects=frame.enhanced_objects, consistent_objects=frame.consistent_objects,
                unverified_objects=frame.unverified_objects, fog_level=frame.fog_level,
                event_id=f"EVT_{uuid4().hex[:10].upper()}", location=location, event_type=event_type,
                severity=severity, notification_status="pending"))
        return emitted

    def active_alerts(self, session_id: str) -> list[str]:
        return list(dict.fromkeys(kind for (sid, kind), state in self._states.items() if sid == session_id and state.fired_at is not None))

