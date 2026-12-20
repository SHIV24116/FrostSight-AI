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
            history = client.get("/api/samples", params={"session_id": session}).json()
            assert frame["source_name"] == "test.avi" and frame["is_upload"]
            assert frame["duration_ms"] > 2000
            assert frame["totals"]["count"] == 1
            assert frame["totals"]["fog"] == {frame["fog_level"]: 1}
            assert 0 <= frame["visibility_score"] <= 100
            assert 0 <= frame["confidence"] <= 1
            assert history[0]["frame_id"] == 0
            assert history[0]["fog_level"] == frame["fog_level"]
            assert not client.get("/api/samples", params={"session_id": "wrong"}).json()
            assert frame["objects"] == [] and frame["unverified_objects"] == 0
            assert frame["method"] in {"clahe", "dcp", "dcp_conservative", "none"}
            for view in ("original", "enhanced"):
                response = client.get(f"/api/frames/{session}/0/{view}")
                assert response.status_code == 200
                assert cv2.imdecode(np.frombuffer(response.content, np.uint8), 1).shape == (360, 640, 3)
            assert client.post("/api/camera/stop", json={"session_id": session}).is_success
            assert client.get("/api/status").json()["state"] == "idle"


def test_visibility_state_rejects_flicker_but_never_hides_unknown():
    from cv_engine.pipeline import VisibilityState
    gate = VisibilityState()
    assert [gate.update(level, None) for level in
            ["light", "dense", "light", "dense", "dense", "unknown", "moderate"]] == [
            "light", "light", "light", "light", "dense", "unknown", "moderate"]
    assert [gate.update("clear", "low_light") for _ in range(5)] == ["moderate"] * 4 + ["clear"]


def test_quality_gates_and_adaptive_sampling():
    from app.pipeline import prepare
    from cv_engine.visibility.fog_classifier import FogClassifier
    model = FogClassifier(main.settings.model_path)
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    assert model.measure(frame)[2] == "blank_signal"
    frame[100:110, 200:220] = 180
    assert model.measure(frame)[2] == "underexposed"
    assert model.measure(255 - frame)[2] == "overexposed"
    stream = iter((i, i * 100, frame) for i in range(5))
    process = lambda image, mode: {}
    assert prepare(stream, process, "auto", 900)[0] == 2
    assert prepare(stream, process, "auto", 900)[0] == 4
    assert prepare(stream, process, "auto", 900) is None


def test_extended_model_uses_separate_calibration_groups(tmp_path):
    import csv
    import joblib
    from cv_engine.config import EXTENDED_FEATURE_NAMES
    from cv_engine.training.train_classifier import train_classifier
    from cv_engine.visibility.fog_classifier import FogClassifier

    # Synthetic rows verify the training interface only.
    data = tmp_path / "features.csv"
    output = tmp_path / "candidate.joblib"
    with data.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["label", "group_id", *EXTENDED_FEATURE_NAMES])
        for group in range(12):
            for i, label in enumerate(["clear", "light", "moderate", "dense"]):
                writer.writerow([label, group, *([i * 10 + group] * len(EXTENDED_FEATURE_NAMES))])
    train_classifier(data, output, calibrate=True)
    bundle = joblib.load(output)
    assert bundle["calibration_groups"]
    assert set(bundle["calibration_groups"]).isdisjoint(bundle["test_groups"])
    image = np.random.default_rng(123).integers(0, 255, (360, 640, 3), dtype=np.uint8)
    _, _, _, votes, score = FogClassifier(output).measure(image)
    assert np.isclose(sum(votes.values()), 1)
    assert 0 <= score <= 100
