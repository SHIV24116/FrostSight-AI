"""ByteTrack tracking per session and the five-frame persistence window.

ByteTrack gives every object a session-local ID on the enhanced view. A track
that only the enhanced view sees is a candidate for ``persistent``; it becomes
persistent once four of the last five processed frames contained it, with the
current frame always required. History is keyed by track ID so two people can
never be combined to reach the threshold.
"""

from __future__ import annotations

from collections import deque
from threading import Lock
from types import SimpleNamespace
from typing import Sequence

import numpy as np

from ai_engine.config import (
    HISTORY_TTL,
    PERSISTENCE_HITS,
    PERSISTENCE_WINDOW,
    TRACK_BUFFER,
    TRACK_HIGH_THRESHOLD,
    TRACK_LOW_THRESHOLD,
    TRACK_MATCH_THRESHOLD,
    TRACK_NEW_THRESHOLD,
)
from ai_engine.matching.matching import Detection

_LABEL_IDS = {"person": 0, "bicycle": 1, "car": 2, "motorcycle": 3, "bus": 5, "truck": 7}


class _Detections:
    """Give BYTETracker the small numpy-backed interface it reads."""

    def __init__(self, detections: Sequence[Detection]) -> None:
        self._xyxy = np.array([item.box for item in detections], dtype=np.float32).reshape(-1, 4)
        self.conf = np.array([item.confidence for item in detections], dtype=np.float32)
        # BYTETracker writes cls into a float output array, so keep numeric IDs.
        self.cls = np.array([_LABEL_IDS[item.label] for item in detections], dtype=np.float32)

    @property
    def xywh(self) -> np.ndarray:
        left, top, right, bottom = self._xyxy.T
        return np.stack(
            [(left + right) / 2, (top + bottom) / 2, right - left, bottom - top], axis=1
        )

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, mask) -> "_Detections":
        sliced = _Detections.__new__(_Detections)
        sliced._xyxy = self._xyxy[mask]
        sliced.conf = self.conf[mask]
        sliced.cls = self.cls[mask]
        return sliced


def _tracker_args() -> SimpleNamespace:
    return SimpleNamespace(
        track_high_thresh=TRACK_HIGH_THRESHOLD,
        track_low_thresh=TRACK_LOW_THRESHOLD,
        new_track_thresh=TRACK_NEW_THRESHOLD,
        track_buffer=TRACK_BUFFER,
        match_thresh=TRACK_MATCH_THRESHOLD,
        fuse_score=True,
    )


class SessionTracker:
    """One tracker and one persistence history per camera session."""

    def __init__(self) -> None:
        try:
            from ultralytics.trackers.byte_tracker import BYTETracker
        except ImportError as exc:  # pragma: no cover - environment check
            raise RuntimeError(
                "The AI engine needs Ultralytics for tracking. Install "
                "ai_engine/requirements.txt into the environment that runs the backend."
            ) from exc
        self._tracker = BYTETracker(_tracker_args())
        self.vehicle_anchors = deque(maxlen=3)
        self._history: dict[int, deque[bool]] = {}
        self._last_seen: dict[int, int] = {}
        self._frame = 0

    def update(self, detections: Sequence[Detection]) -> list[int | None]:
        """Advance ByteTrack one frame and return a track ID per detection."""
        output = self._tracker.update(_Detections(detections))
        track_ids: list[int | None] = [None] * len(detections)
        for row in output:
            index = int(row[7])
            if 0 <= index < len(track_ids):
                track_ids[index] = int(row[4])
        return track_ids

    def record(self, track_ids: Sequence[int | None], enhanced_only: set[int]) -> set[int]:
        """Record this frame for every known track and return persistent IDs.

        A track is persistent when its window holds a full five processed
        frames and at least four of them were enhanced-only hits. The window
        includes the current frame, so the current frame must be a hit.
        """
        self._frame += 1
        current = {track_id for track_id in track_ids if track_id is not None}
        for track_id in current:
            self._last_seen[track_id] = self._frame

        for track_id in set(self._history) | current:
            window = self._history.setdefault(track_id, deque(maxlen=PERSISTENCE_WINDOW))
            window.append(track_id in enhanced_only)

        persistent = {
            track_id
            for track_id in enhanced_only
            if self._is_persistent(self._history.get(track_id))
        }

        # A track that ByteTrack has dropped cannot recover its identity.
        for track_id in [
            track_id
            for track_id in self._history
            if self._frame - self._last_seen.get(track_id, 0) > HISTORY_TTL
        ]:
            self._history.pop(track_id, None)
            self._last_seen.pop(track_id, None)
        return persistent

    @staticmethod
    def _is_persistent(window: deque[bool] | None) -> bool:
        return (
            window is not None
            and len(window) == PERSISTENCE_WINDOW
            and sum(window) >= PERSISTENCE_HITS
        )


class SessionTrackers:
    """Create and release per-session trackers for the public engine."""

    def __init__(self) -> None:
        self._trackers: dict[str, SessionTracker] = {}
        self._lock = Lock()

    def get(self, session_id: str) -> SessionTracker:
        with self._lock:
            tracker = self._trackers.get(session_id)
            if tracker is None:
                tracker = self._trackers[session_id] = SessionTracker()
            return tracker

    def reset(self, session_id: str) -> None:
        with self._lock:
            self._trackers.pop(session_id, None)
