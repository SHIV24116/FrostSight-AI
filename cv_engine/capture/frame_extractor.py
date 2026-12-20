"""Read sampled BGR frames from a local video or webcam."""

from collections.abc import Generator
from math import isfinite
from pathlib import Path
from time import monotonic

import cv2
import numpy as np

from cv_engine.config import FRAME_SIZE, FRAME_STRIDE


def _video_time_ms(capture: cv2.VideoCapture, frame_id: int, previous: int) -> int:
    """Prefer the playback position, estimating from FPS if it stalls."""
    position = capture.get(cv2.CAP_PROP_POS_MSEC)
    if isfinite(position) and position >= 0 and round(position) > previous:
        return round(position)

    if frame_id == 0:
        return 0

    # Some video readers report zero for every position.
    fps = capture.get(cv2.CAP_PROP_FPS)
    if isfinite(fps) and fps > 0:
        estimate = round(frame_id * 1000 / fps)
        if estimate > previous:
            return estimate

    raise OSError("Cannot determine an advancing video timestamp.")


def frames(source: int | str | Path, stride: int = FRAME_STRIDE, *, portrait_native: bool = False) -> Generator[tuple[int, int, np.ndarray], None, None]:
    """Yield (source frame index, elapsed milliseconds, resized BGR image).

    Use contextlib.closing(frames(source)) when stopping before the end.
    Validation and capture start when the first frame is requested.
    """
    if isinstance(stride, bool) or not isinstance(stride, int) or stride < 1:
        raise ValueError("stride must be a positive integer")

    if isinstance(source, bool) or not isinstance(source, (int, str, Path)):
        raise TypeError("source must be a webcam index or a local video path")

    live = isinstance(source, int)
    if live:
        if source < 0:
            raise ValueError("Webcam index must be non-negative")
    else:
        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"Video file not found: {path}")
        source = str(path.resolve())

    capture = cv2.VideoCapture(source)
    try:
        if not capture.isOpened():
            raise OSError(f"Cannot open video source: {source}")

        started = monotonic()
        frame_id = 0
        source_ms = -1
        while True:
            # Advance the decoder without converting discarded 4K frames to BGR.
            if live or frame_id % stride == 0:
                ok, image = capture.read()
            else:
                ok = capture.grab()
            if not ok:
                if live:
                    raise OSError(f"Webcam {source} stopped returning frames")
                if frame_id == 0:
                    raise OSError("Video contains no readable frames")
                # OpenCV can also report a decoding failure as end of file.
                return

            # Keep the original index even when skipping frames.
            if frame_id % stride == 0:
                if live:
                    source_ms = round((monotonic() - started) * 1000)
                else:
                    source_ms = _video_time_ms(capture, frame_id, source_ms)

                # Preserve vertical road geometry for inference. The backend
                # pads only after detection to keep the public JPEG dimensions.
                size = FRAME_SIZE[::-1] if portrait_native and image.shape[0] > image.shape[1] else FRAME_SIZE
                original = cv2.resize(image, size)
                yield frame_id, source_ms, original

            frame_id += 1
    finally:
        capture.release()
