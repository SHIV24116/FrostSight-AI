"""Measure fog-related features on original, unenhanced BGR frames."""

import cv2
import numpy as np

from cv_engine.config import (
    CANNY_HIGH,
    CANNY_LOW,
    DARK_CHANNEL_SIZE,
    FEATURE_NAMES,
    EXTENDED_FEATURE_NAMES,
    FRAME_SIZE,
)

# Reuse the same square neighbourhood for every dark-channel calculation.
_DARK_KERNEL = cv2.getStructuringElement(
    cv2.MORPH_RECT, (DARK_CHANNEL_SIZE, DARK_CHANNEL_SIZE)
)


def extract_features(frame: np.ndarray, *, extended=False) -> dict[str, float]:
    """Return one row of measurements in the configured training column order."""
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
        raise TypeError("Expected a uint8 NumPy array")

    # OpenCV sizes use (width, height), NumPy shapes use (height, width, channels).
    width, height = FRAME_SIZE
    if frame.shape != (height, width, 3):
        raise ValueError(f"Expected a BGR frame with shape {(height, width, 3)}")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Contrast measures the spread of brightness across the whole image.
    contrast = gray.std()

    # Keep signed responses so both light-to-dark and dark-to-light detail count.
    sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

    # Channel 1 in HSV is saturation, measured from 0 to 255 for uint8 input.
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1].mean()

    # Canny marks edges with 255. Count them to get a fraction from 0 to 1.
    edges = cv2.Canny(gray, CANNY_LOW, CANNY_HIGH)
    edge_density = np.count_nonzero(edges) / edges.size

    # Take the minimum across colours first, then across nearby pixels.
    b, g, r = cv2.split(frame)
    channel_min = cv2.min(cv2.min(b, g), r)
    dark_channel = cv2.erode(channel_min, _DARK_KERNEL).mean()

    # Match by name before ordering so a column reorder cannot relabel values.
    measurements = {
        "contrast": contrast,
        "sharpness": sharpness,
        "saturation": saturation,
        "edge_density": edge_density,
        "dark_channel": dark_channel,
    }
    if extended:
        road = gray[height // 2:]
        measurements.update(
            luminance=gray.mean(),
            shadow_fraction=np.count_nonzero(gray < 12) / gray.size,
            highlight_fraction=np.count_nonzero(gray > 243) / gray.size,
            road_contrast=road.std(),
            road_edge_density=np.count_nonzero(edges[height // 2:]) / road.size,
        )
    names = EXTENDED_FEATURE_NAMES if extended else FEATURE_NAMES
    return {name: float(measurements[name]) for name in names}
