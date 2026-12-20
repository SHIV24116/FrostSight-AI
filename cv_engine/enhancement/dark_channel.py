"""Single-frame DCP and an optional, per-stream adaptive video processor."""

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
    blue, green, red = cv2.split(image)
    return cv2.erode(cv2.min(cv2.min(blue, green), red), _KERNEL)


def _atmospheric_light(image: np.ndarray) -> np.ndarray:
    """Estimate scattered light from the brightest 1% of the dark channel."""
    dark = _dark_channel(image)
    count = max(1, dark.size // 100)
    cutoff = np.partition(dark.ravel(), -count)[-count]
    # Include ties so equally bright patches don't depend on partition order.
    # A per-channel median limits the influence of isolated coloured highlights.
    light = np.median(image[np.nonzero(dark >= cutoff)], axis=0)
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


def _validate(frame: np.ndarray) -> None:
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
        raise TypeError("Expected a uint8 NumPy array")
    width, height = FRAME_SIZE
    if frame.shape not in ((height, width, 3), (width, height, 3)):
        raise ValueError(f"Expected a {width}x{height} BGR frame in landscape or portrait")


def _restore(image: np.ndarray, light: np.ndarray, conservative: bool) -> np.ndarray:
    omega = DCP_CONSERVATIVE_OMEGA if conservative else DCP_OMEGA
    # Work on contiguous planes to avoid repeated per-pixel channel reductions.
    planes = cv2.split(image)
    b, g, r = (plane / value for plane, value in zip(planes, light))
    raw = 1.0 - omega * cv2.erode(cv2.min(cv2.min(b, g), r), _KERNEL)
    transmission = _refine_transmission(image, raw)

    restored = cv2.merge([(plane - a) / transmission + a for plane, a in zip(planes, light)])
    np.clip(restored, 0.0, 1.0, out=restored)
    restored *= 255.0
    return np.rint(restored, out=restored).astype(np.uint8)


def apply_dcp(frame: np.ndarray, *, conservative: bool = False) -> np.ndarray:
    """Stateless reference behaviour, including for previously unseen footage."""
    _validate(frame)
    image = frame.astype(np.float32) / 255.0
    return _restore(image, _atmospheric_light(image), conservative)


def _sky_weight(gray: np.ndarray) -> np.ndarray:
    """Estimate bright, smooth sky connected to the top edge at quarter scale."""
    h, w = gray.shape
    small = cv2.resize(gray, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    texture = cv2.absdiff(small, cv2.blur(small, (5, 5)))
    candidates = ((small > 155) & (texture < 6)).astype(np.uint8)
    _, labels = cv2.connectedComponents(candidates)
    top = np.unique(labels[0])
    mask = np.isin(labels, top[top != 0]).astype(np.float32)
    # Fade toward the horizon rather than treating a bright road as sky.
    rows = small.shape[0]
    mask *= np.clip((rows / 2 - np.arange(rows)[:, None]) / (rows / 6), 0, 1)
    return cv2.resize(cv2.GaussianBlur(mask, (11, 11), 2), (w, h))


class VideoDCP:
    """Optional adaptive DCP. Use one instance per camera and reset on seek."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._previous = None
        self._light = None

    def apply(self, frame: np.ndarray, *, conservative: bool = False) -> np.ndarray:
        """Smooth airlight only, protect likely sky and recover lost midtones."""
        _validate(frame)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        thumb = cv2.resize(gray, (32, 18), interpolation=cv2.INTER_AREA)
        if thumb.mean() < 50 or thumb.std() < 2:
            self.reset()
            return apply_dcp(frame, conservative=conservative)

        image = frame.astype(np.float32) / 255.0
        light = _atmospheric_light(image)
        # Discard history on scene cuts or abrupt changes in illumination.
        if (self._previous is not None
                and cv2.absdiff(thumb, self._previous).mean() < 12
                and np.max(np.abs(light - self._light)) < 0.04):
            light = 0.65 * self._light + 0.35 * light
        self._previous, self._light = thumb, light
        result = _restore(image, light, conservative)

        # Lift midtones only when the lower half has actually darkened.
        middle = gray.shape[0] // 2
        loss = gray[middle:].mean() - cv2.cvtColor(result[middle:], cv2.COLOR_BGR2GRAY).mean()
        if loss > 0:
            x = np.arange(256, dtype=np.float32)
            curve = x + min(24, loss * 0.5) * 4 * (x / 255) * (1 - x / 255)
            result = cv2.LUT(result, np.rint(curve).astype(np.uint8))

        sky = 0.8 * _sky_weight(gray)
        return cv2.blendLinear(frame, result, sky, 1.0 - sky)
