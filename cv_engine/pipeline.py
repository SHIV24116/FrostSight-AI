"""Backend-facing interface for capture, fog classification and enhancement.

Create one CVPipeline per worker with a trusted model path. When stopping a
stream early, use contextlib.closing(cv_engine.frames(source)) to release it.
"""

from pathlib import Path

import numpy as np

from cv_engine.capture.frame_extractor import frames as capture_frames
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
        """Return enhanced, fog_level, method and warning for one original frame."""
        fog_level = self._classifier.predict(original)
        return apply_enhancement(original, fog_level, mode)
