"""Turn matched detections into the shared evidence rows and counts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ai_engine.config import (
    CONSISTENT,
    INSUFFICIENT_VISIBILITY,
    PERSISTENT,
    UNKNOWN,
    UNSTABLE,
)
from ai_engine.matching.matching import Detection, MatchResult


def _view(detection: Detection) -> dict:
    """Serialize one side of an object. Pixels never enter this structure."""
    return {"box": list(detection.box), "confidence": round(detection.confidence, 3)}


def _row(
    label: str,
    track_id: int | None,
    original: Detection | None,
    enhanced: Detection | None,
    status: str,
) -> dict:
    return {
        "label": label,
        "track_id": track_id,
        "original": _view(original) if original is not None else None,
        "enhanced": _view(enhanced) if enhanced is not None else None,
        "status": status,
    }


@dataclass(frozen=True)
class Evidence:
    """The AI half of frame.json."""

    objects: list[dict]
    original_objects: int
    enhanced_objects: int
    consistent_objects: int
    unverified_objects: int

    def as_dict(self) -> dict:
        return {
            "objects": self.objects,
            "original_objects": self.original_objects,
            "enhanced_objects": self.enhanced_objects,
            "consistent_objects": self.consistent_objects,
            "unverified_objects": self.unverified_objects,
        }


def build_evidence(
    original: Sequence[Detection],
    enhanced: Sequence[Detection],
    track_ids: Sequence[int | None],
    match: MatchResult,
    persistent_track_ids: set[int],
    fog_level: str,
) -> Evidence:
    """Apply the shared status rules after matching and tracking.

    Row order is deterministic: matched pairs by enhanced index, then
    enhanced-only rows, then original-only losses. Counting non-null views
    separately keeps a lost original box visible as an unverified row instead
    of silently dropping it.
    """
    if len(track_ids) != len(enhanced):
        raise ValueError("Expected one track ID per enhanced detection")

    rows: list[dict] = []
    matched_enhanced: set[int] = set()

    for original_index, enhanced_index in sorted(match.pairs, key=lambda pair: pair[1]):
        matched_enhanced.add(enhanced_index)
        rows.append(
            _row(
                label=enhanced[enhanced_index].label,
                track_id=track_ids[enhanced_index],
                original=original[original_index],
                enhanced=enhanced[enhanced_index],
                status=CONSISTENT,
            )
        )

    for enhanced_index in match.unmatched_enhanced:
        track_id = track_ids[enhanced_index]
        # A track ID can only exist on the enhanced side, so persistence is
        # decided per tracked object, never across different people.
        status = PERSISTENT if track_id is not None and track_id in persistent_track_ids else UNSTABLE
        rows.append(
            _row(
                label=enhanced[enhanced_index].label,
                track_id=track_id,
                original=None,
                enhanced=enhanced[enhanced_index],
                status=status,
            )
        )

    for original_index in match.unmatched_original:
        rows.append(
            _row(
                label=original[original_index].label,
                track_id=None,
                original=original[original_index],
                enhanced=None,
                status=UNSTABLE,
            )
        )

    # Unknown visibility overrides every row, even when the list is empty.
    # The frame-level warning already tells the operator why.
    if fog_level == UNKNOWN:
        for row in rows:
            row["status"] = INSUFFICIENT_VISIBILITY

    consistent = sum(1 for row in rows if row["status"] == CONSISTENT)
    return Evidence(
        objects=rows,
        original_objects=sum(1 for row in rows if row["original"] is not None),
        enhanced_objects=sum(1 for row in rows if row["enhanced"] is not None),
        consistent_objects=consistent,
        unverified_objects=len(rows) - consistent,
    )
