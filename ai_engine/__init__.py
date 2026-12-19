"""FrostSight AI engine: detection evidence for one frame pair.

The backend calls :func:`analyze` once per processed frame and :func:`reset`
when a session stops or fails. Both images are uint8 BGR arrays; neither is
mutated. Results follow contracts/frame.json and never contain pixels.

    result = ai_engine.analyze(session_id, frame_id, original, enhanced, fog_level)

Importing this package is cheap. YOLOv8n weights load on the first frame, or
earlier through :func:`warmup`. Set ``FROSTSIGHT_AI_MODEL`` to another weight
file if needed.
"""

from __future__ import annotations

import numpy as np

from ai_engine.config import FOG_LEVELS, UNKNOWN
from ai_engine.detection.detector import detect
from ai_engine.matching.matching import Detection, match_detections
from ai_engine.tracking.tracker import SessionTrackers
from ai_engine.uncertainty.evidence import build_evidence

__all__ = ["analyze", "reset", "warmup", "configure"]

_TRACKERS = SessionTrackers()


def _validate(session_id: str, frame_id: int, original: np.ndarray, enhanced: np.ndarray, fog_level: str) -> None:
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("session_id must be a non-empty string")
    if not isinstance(frame_id, int) or frame_id < 0:
        raise ValueError("frame_id must be a non-negative integer")
    if fog_level not in FOG_LEVELS:
        raise ValueError(f"Unsupported fog level: {fog_level!r}")
    for name, image in (("original", original), ("enhanced", enhanced)):
        if not isinstance(image, np.ndarray) or image.dtype != np.uint8:
            raise TypeError(f"{name} must be a uint8 NumPy array")
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError(f"{name} must be a BGR image shaped (height, width, 3)")


def _empty() -> dict:
    return {
        "objects": [],
        "original_objects": 0,
        "enhanced_objects": 0,
        "consistent_objects": 0,
        "unverified_objects": 0,
    }


def analyze(
    session_id: str,
    frame_id: int,
    original: np.ndarray,
    enhanced: np.ndarray,
    fog_level: str,
) -> dict:
    """Return objects and the four count fields for one processed frame.

    ``unknown`` means the frame is unusable, so no detector runs and the counts
    stay zero. Tracking still advances with no detections, so a track cannot
    remain persistent across a blocked stretch.
    """
    _validate(session_id, frame_id, original, enhanced, fog_level)
    tracker = _TRACKERS.get(session_id)

    if fog_level == UNKNOWN:
        tracker.record(tracker.update([]), set())
        return _empty()

    original_detections: list[Detection] = detect(original)
    enhanced_detections: list[Detection] = detect(enhanced)
    track_ids = tracker.update(enhanced_detections)

    match = match_detections(original_detections, enhanced_detections)
    enhanced_only = {
        track_ids[index]
        for index in match.unmatched_enhanced
        if track_ids[index] is not None
    }
    persistent = tracker.record(track_ids, enhanced_only)

    evidence = build_evidence(
        original=original_detections,
        enhanced=enhanced_detections,
        track_ids=track_ids,
        match=match,
        persistent_track_ids=persistent,
        fog_level=fog_level,
    )
    return evidence.as_dict()


def reset(session_id: str) -> None:
    """Release tracking state for a stopped or failed session."""
    _TRACKERS.reset(session_id)


def warmup() -> None:
    """Load the detector once so the first live frame does not pay for it."""
    from ai_engine.detection.detector import warmup as load

    load()


def configure(model_path: str) -> None:
    """Use another weight file. Takes effect on the next detection call."""
    from ai_engine.detection.detector import configure as select

    select(model_path)
