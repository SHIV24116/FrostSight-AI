"""Cross-module detection, session and event tests."""
import asyncio

import cv2
import numpy as np
import pytest

import ai_engine
from ai_engine.matching.matching import Detection
from app.config import Settings
from app.engines import AILibraryAdapter, create_engines
from app.pipeline import SessionPipeline
from app.store import LocalEventStore, MediaCache


def test_persistent_person_alert_and_session_reset(tmp_path, monkeypatch):
    class Frames:
        def frames(self, source, stride):
            for index in range(6):
                yield index, index * 100, np.zeros((360, 640, 3), np.uint8)

        def process(self, image, mode):
            return dict(enhanced=image + 1, method="clahe", fog_level="light", warning=None)

    person = Detection("person", (110, 90, 155, 210), 0.91)
    monkeypatch.setattr(ai_engine, "detect", lambda image: [person] if image[0, 0, 0] else [])
    store = LocalEventStore(tmp_path)
    pipeline = SessionPipeline(store, MediaCache(), "Gate", cv=Frames(), ai=AILibraryAdapter(ai_engine))

    async def replay():
        for camera in ("A", "B"):
            session = await pipeline.start(camera)
            await asyncio.wait_for(pipeline._task, 10)
            assert pipeline.state == "idle"
            frame = pipeline.frames[session]
            assert frame.objects[0].status == "persistent"
            assert frame.unverified_objects == 1 and frame.original_objects == 0
            assert [(e.event_type, e.frame_id) for e in store.list(camera)] == [("UNCERTAIN_PERSON", 4)]
            assert session not in ai_engine._TRACKERS._trackers

    asyncio.run(replay())


def test_real_detector_with_cv(tmp_path):
    settings = Settings()
    if not settings.ai_model.is_file():
        pytest.skip("Requires local YOLO weights")
    cv, ai = create_engines("real", settings.model_path, settings.ai_model)
    from pathlib import Path
    image = cv2.imread(str(Path(__file__).resolve().parents[2] / "frontend/public/demo/1-none.jpg"))
    original = cv2.resize(image, (640, 360))
    with cv.session() as process:
        result = process(original, "auto")
    try:
        evidence = ai.analyze("TEST_REAL", 0, original, result["enhanced"], result["fog_level"])
        assert evidence["original_objects"] > 0
        assert evidence["enhanced_objects"] > 0
        assert evidence["consistent_objects"] + evidence["unverified_objects"] == len(evidence["objects"])
        assert ai.analyze("TEST_REAL", 3, original, original, "unknown")["objects"] == []
    finally:
        ai.reset("TEST_REAL")


def test_portrait_inference_and_display_geometry():
    from app.pipeline import display_pair
    cv, _ = create_engines("cv", Settings().model_path)
    image = np.random.default_rng(23).integers(0, 256, (640, 360, 3), dtype=np.uint8)
    with cv.session() as process:
        enhanced = process(image)["enhanced"]
    assert enhanced.shape == image.shape
    obj = {"original": {"box": [0, 0, 360, 640]}, "enhanced": None}
    left, right = display_pair(image, enhanced, {"objects": [obj]})
    assert left.shape == right.shape == (360, 640, 3)
    assert obj["original"]["box"] == [219, 0, 421, 360]
    assert not left[:, :219].any() and not right[:, 421:].any()
