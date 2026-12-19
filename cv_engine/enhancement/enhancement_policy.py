"""Choose and apply enhancement to an already classified original frame."""

import numpy as np

from cv_engine.config import AUTO_POLICY, FRAME_SIZE
from cv_engine.enhancement.clahe import apply_clahe
from cv_engine.enhancement.dark_channel import apply_dcp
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
    frame: np.ndarray, fog_level: str, mode: str = "auto", *, gamma: float = 1.0
) -> dict[str, np.ndarray | str | None]:
    """Return a separate image and its metadata. Gamma applies only after CLAHE."""
    method, warning = select_method(fog_level, mode)

    if method == "none":
        # Bypass still needs the same input checks as the enhancement functions.
        if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8:
            raise TypeError("Expected a uint8 NumPy array")
        width, height = FRAME_SIZE
        if frame.shape != (height, width, 3):
            raise ValueError(f"Expected a BGR frame with shape {(height, width, 3)}")
        enhanced = frame.copy()
    elif method == "clahe":
        enhanced = apply_clahe(frame)
        if gamma != 1.0:
            enhanced = apply_gamma(enhanced, gamma)
    elif method in ("dcp", "dcp_conservative"):
        enhanced = apply_dcp(frame, conservative=method == "dcp_conservative")
    else:
        raise ValueError(f"Unsupported method in AUTO_POLICY: {method!r}")

    return {
        "enhanced": enhanced,
        "fog_level": fog_level,
        "method": method,
        "warning": warning,
    }
