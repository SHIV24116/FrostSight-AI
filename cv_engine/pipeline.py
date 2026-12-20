"""Backend-facing interface for capture, fog classification and enhancement.

Create one CVPipeline per worker. Open a fresh session for each camera start,
restart or seek. Keep frames in order within each session.

    with pipeline.session() as process, closing(pipeline.frames(source)) as stream:
        for frame_id, source_ms, original in stream:
            result = process(original)

Import closing from contextlib to release capture on early exit.
"""

from contextlib import contextmanager
from pathlib import Path

from time import perf_counter
import cv2
import numpy as np
from cv_engine.config import FRAME_SIZE

from cv_engine.capture.frame_extractor import frames as capture_frames
from cv_engine.enhancement.dark_channel import VideoDCP
from cv_engine.enhancement.enhancement_policy import apply_enhancement
from cv_engine.visibility.fog_classifier import FogClassifier


class VisibilityState:
    """Dampen short flips. Never carry a prediction through an unusable frame."""
    def __init__(self):
        self.level = self.pending = None
        self.hits = 0

    def update(self, level, warning):
        if self.level in (None, "unknown") or level in ("unknown", self.level):
            self.level, self.pending, self.hits = level, None, 0
        else:
            self.hits = self.hits + 1 if self.pending == level else 1
            self.pending = level
            required = 2 if level == "dense" else (5 if warning else 3)
            if self.hits >= required:
                self.level, self.pending, self.hits = level, None, 0
        return self.level


class CVPipeline:
    """Reuse a fitted classifier while the backend controls the capture loop."""

    def __init__(self, model_path: str | Path) -> None:
        self._classifier = FogClassifier(model_path)

    # Keep the original generator's stride default, timestamps and close method.
    frames = staticmethod(capture_frames)

    @staticmethod
    def inference_frames(source, stride):
        return capture_frames(source, stride, portrait_native=True)

    def process(
        self, original: np.ndarray, mode: str = "auto"
    ) -> dict[str, np.ndarray | str | None]:
        """Process an independent frame without retaining any temporal history."""
        return self._process(original, mode, None)

    @contextmanager
    def session(self):
        """Yield an adaptive processor scoped to one camera session."""
        video_dcp = VideoDCP()
        visibility = VisibilityState()
        active = True

        def process(original: np.ndarray, mode: str = "auto"):
            if not active:
                raise RuntimeError("Camera session has ended")
            return self._process(original, mode, video_dcp, visibility)

        try:
            yield process
        finally:
            active = False
            video_dcp.reset()

    def _process(
        self, original: np.ndarray, mode: str, video_dcp: VideoDCP | None, visibility=None
    ) -> dict[str, np.ndarray | str | None]:
        """Share classification and policy routing across both processing paths."""
        # The fitted forest expects features from its training resolution.
        classifier_input = cv2.resize(original, FRAME_SIZE) if original.shape[:2] == FRAME_SIZE else original
        start = perf_counter()
        level, warning, quality, votes, score = self._classifier.measure(classifier_input)
        classified = perf_counter()
        if visibility is not None:
            level = visibility.update(level, warning)
        result = apply_enhancement(original, level, mode, video_dcp=video_dcp)
        result.update(quality=quality, visibility_score=score,
                      confidence=round(float(votes[level]), 3) if votes else None,
                      timings_ms={"classification": round((classified-start)*1000, 2),
                                  "enhancement": round((perf_counter()-classified)*1000, 2)})
        if not result["warning"]:
            result["warning"] = warning
        return result
