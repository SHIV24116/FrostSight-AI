"""Single-frame Dark Channel Prior dehazing for original BGR footage."""

import cv2
import numpy as np

from cv_engine.config import (
    DARK_CHANNEL_SIZE,
    DCP_CONSERVATIVE_OMEGA,
    DCP_MIN_TRANSMISSION,
    DCP_OMEGA,
    FRAME_SIZE,
)

_KERNEL = np.ones((DARK_CHANNEL_SIZE, DARK_CHANNEL_SIZE), dtype=np.uint8)


def _dark_channel(image: np.ndarray) -> np.ndarray:
    """Find the lowest colour intensity in each local neighbourhood."""
    return cv2.erode(image.min(axis=2), _KERNEL)


def _atmospheric_light(image: np.ndarray) -> np.ndarray:
    """Estimate the colour of scattered light from the brightest 0.1% of dark-channel values."""
    dark = _dark_channel(image).ravel()
    count = max(1, dark.size // 1000)
    candidates = np.argpartition(dark, -count)[-count:]
    # Average candidate colours to reduce sensitivity to a single bright pixel.
    light = image.reshape(-1, 3)[candidates].mean(axis=0)
    return np.maximum(light, 1.0 / 255.0)


def _refine_transmission(image: np.ndarray, raw: np.ndarray) -> np.ndarray:
    """Use a grayscale guided filter to smooth transmission along image edges."""
    guide = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def mean(values):
        return cv2.blur(values, (31, 31))

    # Fit a local linear relationship between brightness and transmission.
    brightness = mean(guide)
    transmission = mean(raw)
    variance = mean(guide * guide) - brightness * brightness
    covariance = mean(guide * raw) - brightness * transmission
    slope = covariance / (variance + 0.001)  # Stabilize nearly flat regions.
    offset = transmission - slope * brightness
    refined = mean(slope) * guide + mean(offset)
    return np.clip(refined, DCP_MIN_TRANSMISSION, 1.0)


def apply_dcp(frame: np.ndarray, *, conservative: bool = False) -> np.ndarray:
    """Return a new dehazed BGR frame. Use conservative mode for dense fog."""
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
        raise TypeError("Expected a uint8 NumPy array")
    width, height = FRAME_SIZE
    if frame.shape != (height, width, 3):
        raise ValueError(f"Expected a BGR frame with shape {(height, width, 3)}")

    image = frame.astype(np.float32) / 255.0
    light = _atmospheric_light(image)
    omega = DCP_CONSERVATIVE_OMEGA if conservative else DCP_OMEGA
    raw = 1.0 - omega * _dark_channel(image / light)
    transmission = _refine_transmission(image, raw)

    # Broadcast one transmission estimate per pixel across all three channels.
    restored = (image - light) / transmission[:, :, None] + light
    return np.rint(np.clip(restored, 0.0, 1.0) * 255.0).astype(np.uint8)
