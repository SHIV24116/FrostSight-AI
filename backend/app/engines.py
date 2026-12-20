"""Engine selection. Synthetic results require explicit fake mode."""
from dataclasses import dataclass
import importlib
from typing import Iterator
import numpy as np


@dataclass
class FakeCVEngine:
    def frames(self, source: str | int, stride: int = 3) -> Iterator[tuple[int, int, np.ndarray]]:
        # Five synthetic frames make local demos and timed event replay deterministic.
        for frame_id in range(1, 6):
            image = np.zeros((360, 640, 3), dtype=np.uint8)
            image[:, :, :] = 80 + frame_id * 3
            yield frame_id, (frame_id - 1) * 1000, image

    def process(self, original: np.ndarray, mode: str = "auto") -> dict:
        level = "dense" if int(original.mean()) < 100 else "clear"
        selected = mode if mode != "auto" else ("dcp_conservative" if level == "dense" else "none")
        warning = "limited_visibility" if level == "dense" else None
        return {"enhanced": original.copy(), "fog_level": level, "method": selected, "warning": warning}

    def reset(self, session_id: str) -> None:
        return None


@dataclass
class FakeAIEngine:
    def analyze(self, session_id: str, frame_id: int, original: np.ndarray, enhanced: np.ndarray, fog_level: str) -> dict:
        car = {"label": "car", "track_id": 1, "original": {"box": [100, 150, 240, 260], "confidence": 0.78},
               "enhanced": {"box": [104, 151, 242, 261], "confidence": 0.91}, "status": "consistent"}
        objects = [car]
        if frame_id >= 2:
            objects.append({"label": "person", "track_id": 2, "original": None,
                            "enhanced": {"box": [320, 120, 350, 220], "confidence": 0.73},
                            "status": "persistent" if frame_id >= 5 else "unstable"})
        if fog_level == "unknown":
            for item in objects: item["status"] = "insufficient_visibility"
        return {"objects": objects, "original_objects": 1, "enhanced_objects": len(objects),
                "consistent_objects": 1, "unverified_objects": len(objects) - 1}

    def reset(self, session_id: str) -> None:
        return None


class DisabledAI:
    """Keep the v1 wire format without synthesizing detections."""
    def analyze(self, session_id, frame_id, original, enhanced, fog_level):
        return dict(objects=[], original_objects=0, enhanced_objects=0,
                    consistent_objects=0, unverified_objects=0)

    def reset(self, session_id):
        pass


class AILibraryAdapter:
    def __init__(self, module):
        self.module = module

    def warmup(self):
        try:
            self.module.warmup()
        except Exception as exc:
            raise RuntimeError(
                "Could not load YOLO. Check backend/requirements.txt and FROSTSIGHT_AI_MODEL "
                "or select FROSTSIGHT_ENGINE_MODE=cv."
            ) from exc

    def analyze(self, session_id, frame_id, original, enhanced, fog_level):
        return self.module.analyze(session_id, frame_id, original, enhanced, fog_level)
    def reset(self, session_id): return self.module.reset(session_id)


def create_engines(mode, model_path, ai_model=None):
    if mode == "fake":
        return FakeCVEngine(), FakeAIEngine()
    if mode not in {"cv", "real"}:
        raise ValueError("Expected cv, real or fake engine mode")

    from cv_engine.pipeline import CVPipeline
    cv = CVPipeline(model_path)
    if mode == "cv":
        return cv, DisabledAI()

    module = importlib.import_module("ai_engine")
    if not all(callable(getattr(module, name, None)) for name in ("analyze", "reset")):
        raise RuntimeError("AI engine unavailable. Use FROSTSIGHT_ENGINE_MODE=cv")
    if ai_model is not None:
        module.configure(str(ai_model))
    return cv, AILibraryAdapter(module)
