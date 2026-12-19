"""Optional gamma correction for uint8 BGR frames."""

from functools import lru_cache
from math import isfinite

import cv2
import numpy as np

from cv_engine.config import FRAME_SIZE


@lru_cache(maxsize=16)
def _gamma_table(gamma: float) -> np.ndarray:
    """Map each possible channel intensity to its corrected 8-bit value."""
    values = [round(255 * (i / 255) ** gamma) for i in range(256)]
    return np.array(values, dtype=np.uint8)


def apply_gamma(frame: np.ndarray, gamma: float = 1.0) -> np.ndarray:
    """Return a new BGR frame. Gamma below 1 brightens, above 1 darkens."""
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
        raise TypeError("Expected a uint8 NumPy array")

    width, height = FRAME_SIZE
    if frame.shape != (height, width, 3):
        raise ValueError(f"Expected a BGR frame with shape {(height, width, 3)}")
    if isinstance(gamma, bool) or not isfinite(gamma) or gamma <= 0:
        raise ValueError("Gamma must be a finite positive number")

    if gamma == 1.0:
        return frame.copy()

    return cv2.LUT(frame, _gamma_table(float(gamma)))
