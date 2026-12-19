"""Exercise the real classifier and capture stack without accessing a webcam."""
import time

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app import main
from app.engines import create_engines
from app.pipeline import SessionPipeline
from app.store import LocalEventStore, MediaCache


def test_cv_upload_restart_and_snapshots(tmp_path, monkeypatch):
    cv, ai = create_engines("cv", main.settings.model_path)
    pipeline = SessionPipeline(LocalEventStore(tmp_path), MediaCache(), "Test", cv=cv, ai=ai)
    monkeypatch.setattr(main, "pipeline", pipeline)
    monkeypatch.setattr(main, "media", pipeline.media)
    monkeypatch.setattr(main.settings, "engine_mode", "cv")
    monkeypatch.setattr(main.settings, "upload_dir", tmp_path)
    clip = tmp_path / "source.avi"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 3, (640, 360))
    image = np.random.default_rng(42).integers(0, 256, (360, 640, 3), dtype=np.uint8)
    for _ in range(7):
        writer.write(image)
    writer.release()
    with TestClient(main.app) as client:
        video = client.post("/api/upload", files={"file": ("test.avi", clip.read_bytes())}).json()
        assert video["video_id"]
        ids = set()
        for camera in ("ROAD_1", "ROAD_2"):
            request = dict(video, camera_id=camera, mode="auto")
            session = client.post("/api/camera/start", json=request).json()["session_id"]
            assert session not in ids
            ids.add(session)
            assert client.post("/api/camera/start", json=request).status_code == 409
            for _ in range(100):
                status = client.get("/api/status").json()
                if status["frame"] or status["state"] == "offline":
                    break
                time.sleep(.02)
            assert status["engine_mode"] == "cv"
            frame = status["frame"]
            assert frame and frame["frame_id"] == 0 and frame["session_id"] == session
            assert frame["objects"] == [] and frame["unverified_objects"] == 0
            assert frame["method"] in {"clahe", "dcp", "dcp_conservative", "none"}
            for view in ("original", "enhanced"):
                response = client.get(f"/api/frames/{session}/0/{view}")
                assert response.status_code == 200
                assert cv2.imdecode(np.frombuffer(response.content, np.uint8), 1).shape == (360, 640, 3)
            assert client.post("/api/camera/stop", json={"session_id": session}).is_success
            assert client.get("/api/status").json()["state"] == "idle"
