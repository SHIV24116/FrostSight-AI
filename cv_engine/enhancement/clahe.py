"""Local contrast enhancement for light fog."""

import cv2
import numpy as np

from cv_engine.config import CLAHE_CLIP_LIMIT, CLAHE_TILE_GRID, FRAME_SIZE


def apply_clahe(frame: np.ndarray) -> np.ndarray:
    """Return a new BGR frame with enhanced lightness, preserving the input."""
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
        raise TypeError("Expected a uint8 NumPy array")

    width, height = FRAME_SIZE
    if frame.shape not in ((height, width, 3), (width, height, 3)):
        raise ValueError(f"Expected a {width}x{height} BGR frame in landscape or portrait")

    # Process only L so local contrast adjustments do not amplify colour differences.
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    lightness, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=CLAHE_CLIP_LIMIT, tileGridSize=CLAHE_TILE_GRID)
    enhanced = cv2.merge((clahe.apply(lightness), a, b))
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
