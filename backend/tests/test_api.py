import time

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app, settings


def test_api_health_status_and_invalid_upload():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    status = client.get("/api/status")
    assert status.status_code == 200 and status.json()["state"] in {"idle", "running", "offline"}
    response = client.post("/api/upload", files={"file": ("bad.txt", b"not a video")})
    assert response.status_code == 400


def test_valid_upload_returns_opaque_id(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (64, 48))
    writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
    writer.release()
    client = TestClient(app)
    with path.open("rb") as clip:
        response = client.post("/api/upload", files={"file": ("clip.avi", clip, "video/x-msvideo")})
    assert response.status_code == 200
    assert response.json()["video_id"].startswith("V_")


def test_websocket_gets_frame_and_stop_is_idempotently_reported(monkeypatch):
    from app.main import pipeline
    monkeypatch.setattr(settings, "engine_mode", "fake")
    from app.engines import FakeCVEngine, FakeAIEngine
    monkeypatch.setattr(pipeline, "cv", FakeCVEngine())
    monkeypatch.setattr(pipeline, "ai", FakeAIEngine())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/metrics") as socket:
            started = client.post("/api/camera/start", json={"camera_id": "CAM_01", "mode": "auto"})
            assert started.status_code == 200
            frame = socket.receive_json()
            assert frame["session_id"] == started.json()["session_id"]
            assert frame["camera_id"] == "CAM_01"
            assert frame["samples"][-1]["frame_id"] == frame["frame_id"]
            assert len(frame["samples"]) == frame["totals"]["count"]
            assert frame["objects"]
            stopped = client.post("/api/camera/stop", json={"session_id": frame["session_id"]})
            assert stopped.status_code == 200 and stopped.json()["state"] == "idle"


def test_unknown_session_is_conflict():
    response = TestClient(app).post("/api/camera/stop", json={"session_id": "unknown"})
    assert response.status_code == 409
