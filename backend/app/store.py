from pathlib import Path
from threading import Lock
from .models import EventItem


class LocalEventStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._events: dict[str, EventItem] = {}
        self._lock = Lock()
        for path in root.glob("*/metadata.json"):
            try:
                item = EventItem.model_validate_json(path.read_text(encoding="utf-8"))
                self._events[item.event_id] = item
            except (ValueError, OSError):
                continue

    def put(self, event: EventItem, original: bytes | None = None, enhanced: bytes | None = None) -> EventItem:
        with self._lock:
            if event.event_id in self._events:
                return self._events[event.event_id]
            folder = self.root / event.event_id
            folder.mkdir(parents=True, exist_ok=True)
            if original is not None: (folder / "original.jpg").write_bytes(original)
            if enhanced is not None: (folder / "enhanced.jpg").write_bytes(enhanced)
            event.original_url = f"/api/events/{event.event_id}/original.jpg"
            event.enhanced_url = f"/api/events/{event.event_id}/enhanced.jpg"
            (folder / "metadata.json").write_text(event.model_dump_json(), encoding="utf-8")
            self._events[event.event_id] = event
            return event

    def list(self, camera_id: str | None = None) -> list[EventItem]:
        with self._lock:
            events = list(self._events.values())
        if camera_id: events = [item for item in events if item.camera_id == camera_id]
        return sorted(events, key=lambda item: item.timestamp, reverse=True)

    def get(self, event_id: str) -> EventItem | None:
        return self._events.get(event_id)

    def update_notification(self, event_id: str, status: str) -> None:
        with self._lock:
            event = self._events.get(event_id)
            if event is None: return
            event.notification_status = status
            (self.root / event_id / "metadata.json").write_text(event.model_dump_json(), encoding="utf-8")

    def snapshot(self, event_id: str, view: str) -> bytes | None:
        if view not in {"original", "enhanced"}: return None
        path = self.root / event_id / f"{view}.jpg"
        try: return path.read_bytes()
        except OSError: return None


class MediaCache:
    def __init__(self, max_items: int = 30):
        self.max_items = max_items
        self._items: dict[tuple[str, int, str], bytes] = {}
        self._lock = Lock()

    def put(self, session_id: str, frame_id: int, view: str, data: bytes) -> None:
        with self._lock:
            self._items[(session_id, frame_id, view)] = data
            while len(self._items) > self.max_items:
                del self._items[next(iter(self._items))]

    def get(self, session_id: str, frame_id: int, view: str) -> bytes | None:
        return self._items.get((session_id, frame_id, view))

