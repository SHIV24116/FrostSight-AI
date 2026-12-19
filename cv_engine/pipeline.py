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

import numpy as np

from cv_engine.capture.frame_extractor import frames as capture_frames
from cv_engine.enhancement.dark_channel import VideoDCP
from cv_engine.enhancement.enhancement_policy import apply_enhancement
from cv_engine.visibility.fog_classifier import FogClassifier


class CVPipeline:
    """Reuse a fitted classifier while the backend controls the capture loop."""

    def __init__(self, model_path: str | Path) -> None:
        self._classifier = FogClassifier(model_path)

    # Keep the original generator's stride default, timestamps and close method.
    frames = staticmethod(capture_frames)

    def process(
        self, original: np.ndarray, mode: str = "auto"
    ) -> dict[str, np.ndarray | str | None]:
        """Process an independent frame without retaining any temporal history."""
        return self._process(original, mode, None)

    @contextmanager
    def session(self):
        """Yield an adaptive processor scoped to one camera session."""
        video_dcp = VideoDCP()
        active = True

        def process(original: np.ndarray, mode: str = "auto"):
            if not active:
                raise RuntimeError("Camera session has ended")
            return self._process(original, mode, video_dcp)

        try:
            yield process
        finally:
            active = False
            video_dcp.reset()

    def _process(
        self, original: np.ndarray, mode: str, video_dcp: VideoDCP | None
    ) -> dict[str, np.ndarray | str | None]:
        """Share classification and policy routing across both processing paths."""
        fog_level = self._classifier.predict(original)
        return apply_enhancement(original, fog_level, mode, video_dcp=video_dcp)
