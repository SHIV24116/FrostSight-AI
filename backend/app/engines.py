"""Deterministic stand-ins for the CV and AI libraries described by contracts/README.md."""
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


class CVLibraryAdapter:
    """Adapter for the public functions specified in contracts/README.md."""
    def __init__(self, module): self.module = module
    def frames(self, source, stride=3): return self.module.frames(source, stride)
    def process(self, original, mode="auto"): return self.module.process(original, mode)
    def reset(self, session_id): return None


class AILibraryAdapter:
    def __init__(self, module): self.module = module
    def analyze(self, session_id, frame_id, original, enhanced, fog_level):
        return self.module.analyze(session_id, frame_id, original, enhanced, fog_level)
    def reset(self, session_id): return self.module.reset(session_id)


def create_engines(mode: str = "fake"):
    if mode == "fake":
        return FakeCVEngine(), FakeAIEngine()
    if mode != "real":
        raise ValueError("engine mode must be fake or real")
    try:
        cv_module = importlib.import_module("cv_engine")
        ai_module = importlib.import_module("ai_engine")
        for name in ("frames", "process"):
            if not callable(getattr(cv_module, name, None)):
                raise ImportError(f"cv_engine.{name} is not implemented")
        for name in ("analyze", "reset"):
            if not callable(getattr(ai_module, name, None)):
                raise ImportError(f"ai_engine.{name} is not implemented")
    except ImportError as exc:
        raise RuntimeError("real engines are unavailable; implement the module APIs in the project READMEs first") from exc
    return CVLibraryAdapter(cv_module), AILibraryAdapter(ai_module)

