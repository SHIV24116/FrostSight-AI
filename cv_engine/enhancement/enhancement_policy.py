"""Choose and apply enhancement to an already classified original frame."""

import numpy as np

from cv_engine.config import AUTO_POLICY, FRAME_SIZE
from cv_engine.enhancement.clahe import apply_clahe
from cv_engine.enhancement.dark_channel import VideoDCP, apply_dcp
from cv_engine.enhancement.gamma_correction import apply_gamma


def select_method(fog_level: str, mode: str = "auto") -> tuple[str, str | None]:
    """Return the effective method and warning, respecting the shared override rules."""
    if fog_level not in AUTO_POLICY:
        raise ValueError(f"Unsupported fog level: {fog_level!r}")
    if mode not in ("auto", "none", "clahe", "dcp"):
        raise ValueError(f"Unsupported enhancement mode: {mode!r}")

    method, warning = AUTO_POLICY[fog_level]
    if mode != "auto" and fog_level in ("light", "moderate"):
        method = mode
    return method, warning


def apply_enhancement(
    frame: np.ndarray,
    fog_level: str,
    mode: str = "auto",
    *,
    gamma: float = 1.0,
    video_dcp: VideoDCP | None = None,
) -> dict[str, np.ndarray | str | None]:
    """Pass one VideoDCP per stream for adaptive dehazing. Omit for stateless DCP."""
    method, warning = select_method(fog_level, mode)

    # Do not smooth across gaps where DCP was bypassed.
    if video_dcp is not None and method in ("none", "clahe"):
        video_dcp.reset()

    if method == "none":
        # Bypass still needs the same input checks as the enhancement functions.
        if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
            raise TypeError("Expected a uint8 NumPy array")
        width, height = FRAME_SIZE
        if frame.shape not in ((height, width, 3), (width, height, 3)):
            raise ValueError(f"Expected a {width}x{height} BGR frame in landscape or portrait")
        enhanced = frame.copy()
    elif method == "clahe":
        enhanced = apply_clahe(frame)
        if gamma != 1.0:
            enhanced = apply_gamma(enhanced, gamma)
    elif method in ("dcp", "dcp_conservative"):
        dehaze = video_dcp.apply if video_dcp is not None else apply_dcp
        enhanced = dehaze(frame, conservative=method == "dcp_conservative")
    else:
        raise ValueError(f"Unsupported method in AUTO_POLICY: {method!r}")

    return {
        "enhanced": enhanced,
        "fog_level": fog_level,
        "method": method,
        "warning": warning,
    }
