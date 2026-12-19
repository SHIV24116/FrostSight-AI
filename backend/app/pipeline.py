import asyncio
from contextlib import ExitStack, nullcontext
from concurrent.futures import ThreadPoolExecutor
import io
import logging
import time
from datetime import datetime, timezone
from uuid import uuid4
import numpy as np
from PIL import Image
from .engines import DisabledAI
from .events import EventRules
from .models import FrameResult
from .store import LocalEventStore, MediaCache

logger = logging.getLogger(__name__)


def _jpeg(image: np.ndarray) -> bytes:
    rgb = image[:, :, ::-1] if image.shape[-1] == 3 else image
    out = io.BytesIO()
    Image.fromarray(rgb).save(out, format="JPEG", quality=85)
    return out.getvalue()


class SessionPipeline:
    def __init__(self, events: LocalEventStore, media: MediaCache, location: str, queue_size: int = 3, cv=None, ai=None, stride: int = 3, delivery=None):
        self.events, self.media, self.location = events, media, location
        self.cv, self.ai, self.rules = cv, ai or DisabledAI(), EventRules()
        self.stride = stride
        self.delivery = delivery
        self.queue: asyncio.Queue[FrameResult] = asyncio.Queue(maxsize=queue_size)
        self.frames: dict[str, FrameResult] = {}
        self.session_id: str | None = None
        self.camera_id: str | None = None
        self.state = "idle"
        self.message: str | None = None
        self._task: asyncio.Task | None = None

    async def start(self, camera_id: str, mode: str = "auto", video_path: str | int | None = None) -> str:
        if self.state in {"running", "starting", "stopping"}: raise RuntimeError("a session is already running")
        if self._task and not self._task.done():
            raise RuntimeError("previous session is closing")
        if self.session_id and self.camera_id:
            self.rules.reset(self.session_id, self.camera_id)
        self.frames.clear()
        self.session_id, self.camera_id = f"S_{uuid4().hex[:10].upper()}", camera_id
        self.state, self.message = "starting", None
        self.queue = asyncio.Queue(maxsize=self.queue.maxsize)
        self._task = asyncio.create_task(self._run(camera_id, mode, video_path, self.session_id))
        return self.session_id

    async def _run(self, camera_id: str, mode: str, video_path: str | int | None, session_id: str) -> None:
        worker = ThreadPoolExecutor(max_workers=1)
        loop = asyncio.get_running_loop()
        stack = ExitStack()
        try:
            started = time.monotonic()
            last_frame_id = -1
            count = 0
            playback = None
            self.state = "running"
            # Run all native calls, including close, on the same worker. On
            # cancellation close queues behind any in-flight OpenCV operation.
            process = stack.enter_context(self.cv.session() if hasattr(self.cv, "session")
                                          else nullcontext(self.cv.process))
            source = video_path if video_path is not None else camera_id
            stream = iter(self.cv.frames(source, self.stride))
            if hasattr(stream, "close"):
                stack.callback(stream.close)
            while self.state == "running":
                item = await loop.run_in_executor(worker, next, stream, None)
                if item is None:
                    break
                frame_id, source_ms, original = item
                if isinstance(video_path, str):
                    if playback is None:
                        playback = time.monotonic() - source_ms / 1000
                    await asyncio.sleep(max(0, playback + source_ms / 1000 - time.monotonic()))
                count += 1
                if frame_id <= last_frame_id: raise ValueError("engine frame_id must increase within a session")
                last_frame_id = frame_id
                if original is None or original.shape != (360, 640, 3) or original.dtype != np.uint8:
                    raise ValueError("CV engine must return uint8 BGR frames shaped (360, 640, 3)")
                processed = await loop.run_in_executor(worker, process, original.copy(), mode)
                enhanced = processed.get("enhanced")
                if enhanced is None or enhanced.shape != (360, 640, 3) or enhanced.dtype != np.uint8:
                    raise ValueError("CV engine must return uint8 BGR enhanced frames shaped (360, 640, 3)")
                analysed = self.ai.analyze(session_id, frame_id, original.copy(), enhanced.copy(), processed["fog_level"])
                frame = FrameResult(camera_id=camera_id, session_id=session_id, frame_id=frame_id, source_ms=source_ms,
                    timestamp=datetime.now(timezone.utc), state="running", fps=round((count - 1) / max(time.monotonic() - started, .001), 1),
                    method=processed["method"], fog_level=processed["fog_level"], warning=processed["warning"], **analysed)
                original_jpeg, enhanced_jpeg = _jpeg(original), _jpeg(enhanced)
                self.media.put(session_id, frame_id, "original", original_jpeg)
                self.media.put(session_id, frame_id, "enhanced", enhanced_jpeg)
                fired_events = self.rules.evaluate(frame, self.location)
                frame = frame.model_copy(update={"active_alerts": tuple(self.rules.active_alerts(session_id))})
                self.frames[session_id] = frame
                for event in fired_events:
                    if not self.delivery:
                        event.notification_status = "skipped"
                    stored = self.events.put(event, original_jpeg, enhanced_jpeg)
                    if self.delivery:
                        asyncio.create_task(self._deliver(stored, original_jpeg, enhanced_jpeg))
                if self.queue.full():
                    try: self.queue.get_nowait()
                    except asyncio.QueueEmpty: pass
                await self.queue.put(frame)
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Session processing failed for %s", session_id)
            self.state = "offline"
            self.message = ("Camera unavailable. Check the device or choose a video."
                            if isinstance(video_path, int) and not count
                            else "Capture or processing failed. Check the backend log.")
        finally:
            try:
                await loop.run_in_executor(worker, stack.close)
            finally:
                worker.shutdown(wait=False)
            self.ai.reset(session_id)
            if self.state in {"running", "stopping"}:
                self.state = "idle"

    async def stop(self, session_id: str) -> None:
        if session_id != self.session_id: raise KeyError("unknown session")
        if self.state == "stopping":
            await asyncio.gather(self._task, return_exceptions=True)
            return
        self.state = "stopping"
        self.rules.reset(session_id, self.camera_id)
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

        self.state = "idle"

    async def _deliver(self, event, original: bytes, enhanced: bytes) -> None:
        for attempt in range(3):
            try:
                await asyncio.to_thread(self.delivery.deliver, event, original, enhanced)
                return
            except Exception:
                if attempt == 2:
                    logger.error("Event delivery failed after retries for %s", event.event_id)
                    self.events.update_notification(event.event_id, "failed")
                else:
                    await asyncio.sleep(2 ** attempt)

    def status(self):
        return ("running" if self.state == "stopping" else self.state), self.camera_id, self.session_id, self.message, self.frames.get(self.session_id or "")

