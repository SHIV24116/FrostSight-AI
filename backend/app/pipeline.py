from ai_engine.uncertainty.review import CandidateReview, RecallGuard
from collections import Counter, deque
from pathlib import Path
import re
import asyncio
from contextlib import ExitStack, nullcontext
from concurrent.futures import ThreadPoolExecutor
import logging
import time
from datetime import datetime, timezone
from uuid import uuid4
import numpy as np
import cv2
from .engines import DisabledAI
from .events import EventRules
from .models import FrameResult
from .store import LocalEventStore, MediaCache

logger = logging.getLogger(__name__)


def _jpeg(image: np.ndarray) -> bytes:
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return encoded.tobytes()


def display_pair(original, enhanced, evidence):
    """Map portrait pixels and both sets of boxes to the same v1 canvas."""
    height, width = original.shape[:2]
    if width >= height:
        return original, enhanced
    scaled = round(width * 360 / height)
    left = (640 - scaled) // 2

    def pad(image):
        out = np.zeros((360, 640, 3), dtype=np.uint8)
        out[:, left:left + scaled] = cv2.resize(image, (scaled, 360), interpolation=cv2.INTER_AREA)
        return out

    for obj in [*evidence["objects"], *evidence.get("review_objects", ())]:
        for view in ("original", "enhanced"):
            if obj[view]:
                x, y, r, b = obj[view]["box"]
                obj[view]["box"] = [left + round(x * scaled / width), round(y * 360 / height),
                                    left + round(r * scaled / width), round(b * 360 / height)]
    return pad(original), pad(enhanced)


def upload_info(path):
    name = re.sub(r"^V_[A-F0-9]{10}_", "", Path(path).name)
    cap = cv2.VideoCapture(str(path))
    try:
        fps, count = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = round(1000 * count / fps) if fps > 0 and count > 0 and np.isfinite(count / fps) else None
        return name, duration
    finally:
        cap.release()


def prepare(stream, process, mode, target_ms=None):
    start = time.monotonic()
    item = next(stream, None)
    # Bound skips to two sampled frames. Keep the final frame at EOF.
    if target_ms is not None:
        for _ in range(2):
            if item is None or item[1] >= target_ms:
                break
            newer = next(stream, None)
            if newer is None:
                break
            item = newer
    if item is None:
        return None
    frame_id, source_ms, original = item
    decode_ms = round((time.monotonic() - start) * 1000, 2)
    if original is None or original.shape not in ((360, 640, 3), (640, 360, 3)) or original.dtype != np.uint8:
        raise ValueError("Invalid input frame")
    processed = process(original.copy(), mode)
    return frame_id, source_ms, original, processed, decode_ms


class SessionPipeline:
    def __init__(self, events: LocalEventStore, media: MediaCache, location: str, queue_size: int = 3, cv=None, ai=None, stride: int = 3, delivery=None):
        self.events, self.media, self.location = events, media, location
        self.cv, self.ai, self.rules = cv, ai or DisabledAI(), EventRules()
        self.stride = stride
        self.delivery = delivery
        self.queue: asyncio.Queue[FrameResult] = asyncio.Queue(maxsize=queue_size)
        self.samples = deque(maxlen=3600)
        self.frames: dict[str, FrameResult] = {}
        self.session_id: str | None = None
        self.camera_id: str | None = None
        self.state = "idle"
        self.message: str | None = None
        self._task: asyncio.Task | None = None

    async def start(self, camera_id: str, mode: str = "auto", video_path: str | int | None = None, *, adaptive=False) -> str:
        if self.state in {"running", "starting", "stopping"}: raise RuntimeError("a session is already running")
        if self._task and not self._task.done():
            raise RuntimeError("previous session is closing")
        if self.session_id and self.camera_id:
            self.rules.reset(self.session_id, self.camera_id)
        self.samples.clear()
        self.frames.clear()
        self.session_id, self.camera_id = f"S_{uuid4().hex[:10].upper()}", camera_id
        self.state, self.message = "starting", None
        self.queue = asyncio.Queue(maxsize=self.queue.maxsize)
        self._task = asyncio.create_task(self._run(camera_id, mode, video_path, self.session_id, adaptive))
        return self.session_id

    async def _run(self, camera_id: str, mode: str, video_path: str | int | None, session_id: str, adaptive: bool) -> None:
        worker = ThreadPoolExecutor(max_workers=1)
        loop = asyncio.get_running_loop()
        stack = ExitStack()
        pending = None
        try:
            started = time.monotonic()
            last_frame_id = -1
            count = 0
            review = CandidateReview()
            recall = RecallGuard()
            playback = None
            upload = isinstance(video_path, (str, Path))
            name, duration = (await loop.run_in_executor(worker, upload_info, video_path)
                              if upload else (self.location, None))
            distribution = Counter()
            matched = unverified = 0
            recent = deque()
            methods = Counter()
            self.state = "running"
            # Keep capture, CV and stream close on the same worker. On
            # cancellation close queues behind any in-flight OpenCV operation.
            process = stack.enter_context(self.cv.session() if hasattr(self.cv, "session")
                                          else nullcontext(self.cv.process))
            source = video_path if video_path is not None else camera_id
            capture = getattr(self.cv, "inference_frames", self.cv.frames)
            stream = iter(capture(source, self.stride))
            if hasattr(stream, "close"):
                stack.callback(stream.close)
            # One ordered CV worker can prepare the next video frame while YOLO runs.
            def submit():
                target = None
                if adaptive and upload and playback is not None:
                    target = (time.monotonic() - playback) * 1000 - 150
                return loop.run_in_executor(worker, prepare, stream, process, mode, target)

            pending = submit()
            while self.state == "running":
                item = await pending
                if item is None:
                    break
                frame_id, source_ms, original, processed, decode_ms = item
                if isinstance(video_path, str):
                    if playback is None:
                        playback = time.monotonic() - source_ms / 1000
                    await asyncio.sleep(max(0, playback + source_ms / 1000 - time.monotonic()))
                count += 1
                if frame_id <= last_frame_id: raise ValueError("engine frame_id must increase within a session")
                last_frame_id = frame_id
                if upload:
                    pending = submit()
                enhanced = processed.get("enhanced")
                if enhanced is None or enhanced.shape != original.shape or enhanced.dtype != np.uint8:
                    raise ValueError("CV engine must return uint8 BGR enhanced frames shaped (360, 640, 3)")
                ai_start = time.monotonic()
                analysis = loop.run_in_executor(
                    None, self.ai.analyze, session_id, frame_id,
                    original.copy(), enhanced.copy(), processed["fog_level"],
                )
                try:
                    analysed = await asyncio.shield(analysis)
                except asyncio.CancelledError:
                    await asyncio.gather(analysis, return_exceptions=True)
                    raise
                ai_ms = round((time.monotonic() - ai_start) * 1000, 2)
                height, width = original.shape[:2]
                analysed = review.split(analysed, width, height)
                original, enhanced = display_pair(original, enhanced, analysed)
                recall.apply(analysed, original.shape[0])
                if not upload:
                    pending = submit()
                distribution[processed["fog_level"]] += 1
                methods[processed["method"]] += 1
                matched += analysed["consistent_objects"]
                unverified += analysed["unverified_objects"]
                recent.append((source_ms, analysed["consistent_objects"], analysed["unverified_objects"]))
                while recent[0][0] < source_ms - 5000:
                    recent.popleft()
                totals = dict(count=count, fog=dict(distribution), methods=dict(methods),
                              matched=matched, unverified=unverified,
                              recent_matched=sum(x[1] for x in recent),
                              recent_unverified=sum(x[2] for x in recent))
                encode_start = time.monotonic()
                original_jpeg = _jpeg(original)
                enhanced_jpeg = original_jpeg if processed["method"] == "none" else _jpeg(enhanced)
                timings = dict(processed.get("timings_ms", {}), decode=decode_ms, ai=ai_ms,
                               encode=round((time.monotonic()-encode_start)*1000, 2))
                frame = FrameResult(source_name=name, is_upload=upload, duration_ms=duration, totals=totals,
                    timings_ms=timings, quality=processed.get("quality"), confidence=processed.get("confidence"),
                    visibility_score=processed.get("visibility_score"),
                    camera_id=camera_id, session_id=session_id, frame_id=frame_id, source_ms=source_ms,
                    timestamp=datetime.now(timezone.utc), state="running", fps=round((count - 1) / max(time.monotonic() - started, .001), 1),
                    method=processed["method"], fog_level=processed["fog_level"], warning=processed["warning"], **analysed)
                self.media.put(session_id, frame_id, "original", original_jpeg)
                self.media.put(session_id, frame_id, "enhanced", enhanced_jpeg)
                fired_events = self.rules.evaluate(frame, name)
                frame = frame.model_copy(update={"active_alerts": tuple(self.rules.active_alerts(session_id)), "alert_states": self.rules.progress.copy()})
                self.frames[session_id] = frame
                self.samples.append({
                    "fps": frame.fps, "method": frame.method, "visibility_score": frame.visibility_score,
                    "frame_id": frame.frame_id, "source_ms": frame.source_ms,
                    "fog_level": frame.fog_level, "active_alerts": frame.active_alerts,
                    "consistent_objects": frame.consistent_objects,
                    "unverified_objects": frame.unverified_objects,
                })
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
                if pending is not None:
                    await asyncio.gather(pending, return_exceptions=True)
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

