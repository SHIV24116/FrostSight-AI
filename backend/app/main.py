import asyncio
from contextlib import asynccontextmanager
import re
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from .config import get_settings
from .aws import AwsEventService
from .engines import create_engines
from .models import CameraStartRequest, EventItem, SessionRequest, StatusResponse
from .pipeline import SessionPipeline
from .store import LocalEventStore, MediaCache

settings = get_settings()
events, media = LocalEventStore(settings.event_dir), MediaCache()
aws_events = AwsEventService(
    settings.s3_bucket, settings.dynamodb_table, settings.sns_topic_arn,
    settings.aws_region, settings.aws_profile,
) if settings.s3_bucket and settings.dynamodb_table else None
cv_engine, ai_engine = create_engines(settings.engine_mode, settings.model_path, settings.ai_model)
pipeline = SessionPipeline(events, media, settings.default_location, settings.live_queue_size, cv=cv_engine, ai=ai_engine, stride=settings.camera_stride, delivery=aws_events)


pipeline.rules.cooldown_ms = settings.event_cooldown_seconds * 1000


@asynccontextmanager
async def lifespan(app):
    if settings.engine_mode == "real":
        await asyncio.to_thread(ai_engine.warmup)
    try:
        yield
    finally:
        if pipeline.session_id and pipeline.state in {"running", "starting"}:
            await pipeline.stop(pipeline.session_id)


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
async def health(): return {"status": "ok", "environment": settings.environment}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith((".mp4", ".mov", ".avi", ".mkv", ".webm")):
        raise HTTPException(400, detail={"code": "invalid_upload", "message": "unsupported video extension"})
    video_id = f"V_{uuid.uuid4().hex[:10].upper()}"
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", file.filename).lstrip(".") or "upload.video"
    path = settings.upload_dir / f"{video_id}_{safe_name}"
    size = 0
    with path.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                out.close()
                path.unlink(missing_ok=True)
                raise HTTPException(400, detail={"code": "upload_too_large", "message": "file exceeds configured limit"})
            out.write(chunk)
    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(400, detail={"code": "invalid_upload", "message": "empty file"})
    try:
        import cv2
        capture = cv2.VideoCapture(str(path))
        try:
            valid = capture.isOpened() and capture.read()[0]
        finally:
            capture.release()
        if not valid: raise ValueError("video contains no decodable frame")
    except ImportError:
        path.unlink(missing_ok=True)
        raise HTTPException(503, detail={"code": "decoder_unavailable", "message": "video validation requires OpenCV"})
    except Exception:
        path.unlink(missing_ok=True)
        raise HTTPException(400, detail={"code": "invalid_upload", "message": "video could not be decoded"})
    return {"video_id": video_id}


@app.post("/api/camera/start")
async def start(request: CameraStartRequest):
    source: str | int = settings.default_camera_index
    if request.video_id:
        path = settings.resolve_video(request.video_id)
        if path is None: raise HTTPException(400, detail={"code": "invalid_video_id", "message": "unknown uploaded video"})
        source = str(path)
    try: session_id = await pipeline.start(request.camera_id, request.mode, source, adaptive=request.adaptive_sampling)
    except RuntimeError as exc: raise HTTPException(409, detail={"code": "session_conflict", "message": str(exc)})
    return {"session_id": session_id, "state": "running"}


@app.post("/api/camera/stop")
async def stop(request: SessionRequest):
    try: await pipeline.stop(request.session_id)
    except KeyError as exc: raise HTTPException(409, detail={"code": "unknown_session", "message": str(exc)})
    return {"state": "idle"}


@app.get("/api/status", response_model=StatusResponse)
async def status():
    state, camera, session, message, frame = pipeline.status()
    return StatusResponse(engine_mode=settings.engine_mode, state=state, camera_id=camera, session_id=session, message=message, frame=frame)


@app.get("/api/samples")
async def samples(session_id: str, after: int = -1):
    """Backfill frames missed between WebSocket messages, including after reload."""
    if session_id != pipeline.session_id:
        return []
    return [row for row in pipeline.samples if row["frame_id"] > after]


@app.websocket("/ws/metrics")
async def metrics(socket: WebSocket):
    await socket.accept(); session = pipeline.session_id; last_frame_id = -1
    try:
        while socket.client_state.name == "CONNECTED":
            if pipeline.session_id != session:
                session = pipeline.session_id
                last_frame_id = -1
            frame = pipeline.frames.get(session or "")
            if frame and frame.frame_id > last_frame_id:
                payload = frame.model_dump(mode="json")
                # Deliver skipped samples atomically with the frame that uses them.
                batch = []
                for sample in reversed(pipeline.samples):
                    if sample["frame_id"] <= last_frame_id:
                        break
                    batch.append(sample)
                payload["samples"] = list(reversed(batch))
                await socket.send_json(payload)
                last_frame_id = frame.frame_id
            try:
                message = await asyncio.wait_for(socket.receive(), timeout=.1)
                if message["type"] == "websocket.disconnect":
                    break
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect, asyncio.CancelledError):
        return


@app.get("/api/events")
async def list_events(camera_id: str | None = Query(default=None)):
    # Keep local history visible while Lambda indexes new events or AWS is offline.
    history = {item.event_id: item for item in events.list(camera_id)}
    if aws_events:
        try:
            rows = await asyncio.to_thread(aws_events.list_events, camera_id)
            for row in rows:
                item = EventItem.model_validate(row)
                if item.event_id in history:
                    local = history[item.event_id]
                    item.original_url, item.enhanced_url = local.original_url, local.enhanced_url
                else:
                    item.original_url, item.enhanced_url = await asyncio.to_thread(aws_events.signed_snapshot_urls, item.event_id)
                history[item.event_id] = item
        except Exception:
            import logging
            logging.getLogger(__name__).warning("Cloud history unavailable, using cached events")
    return [item.model_dump(mode="json") for item in sorted(history.values(), key=lambda e: e.timestamp, reverse=True)]


async def _mjpeg(view: str):
    last_key = None
    session_id = pipeline.session_id
    while session_id == pipeline.session_id:
        frame = pipeline.frames.get(session_id or "")
        if frame:
            key = (frame.session_id, frame.frame_id)
            data = media.get(frame.session_id, frame.frame_id, view)
            if data and key != last_key:
                last_key = key
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n"
        if pipeline.state in {"idle", "offline"} and (not frame or (frame.session_id, frame.frame_id) == last_key): break
        await asyncio.sleep(.1)


@app.get("/api/stream/original")
async def stream_original(): return StreamingResponse(_mjpeg("original"), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/api/stream/enhanced")
async def stream_enhanced(): return StreamingResponse(_mjpeg("enhanced"), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/api/events/{event_id}/{view}.jpg")
async def event_snapshot(event_id: str, view: str):
    data = events.snapshot(event_id, view)
    if data is None: raise HTTPException(404, detail={"code": "snapshot_unavailable", "message": "event snapshot is unavailable"})
    return Response(data, media_type="image/jpeg")


@app.get("/api/frames/{session_id}/{frame_id}/{view}")
async def frame_image(session_id: str, frame_id: int, view: str):
    if view not in {"original", "enhanced"}: raise HTTPException(400, detail={"code": "invalid_view", "message": "view must be original or enhanced"})
    data = media.get(session_id, frame_id, view)
    if data is None: raise HTTPException(404, detail={"code": "frame_evicted", "message": "frame is no longer in the bounded cache"})
    # A session/frame/view URL is immutable. Reuse decoded pairs on pause.
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60, immutable"})

