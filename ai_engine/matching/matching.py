"""Match original and enhanced detections one-to-one by class and overlap."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ai_engine.config import MATCH_IOU


@dataclass(frozen=True)
class Detection:
    """One detector result in source pixels with an exclusive right and bottom edge."""

    label: str
    box: tuple[int, int, int, int]
    confidence: float


@dataclass(frozen=True)
class MatchResult:
    """Accepted pairs plus the indices left over on each side."""

    pairs: tuple[tuple[int, int], ...]
    unmatched_original: tuple[int, ...]
    unmatched_enhanced: tuple[int, ...]


def iou(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> float:
    """Return intersection over union for two boxes, or 0 when they do not overlap."""
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[2], second[2])
    bottom = min(first[3], second[3])
    if right <= left or bottom <= top:
        return 0.0
    intersection = (right - left) * (bottom - top)
    first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = first_area + second_area - intersection
    return intersection / union if union else 0.0


def match_detections(
    original: Sequence[Detection],
    enhanced: Sequence[Detection],
    threshold: float = MATCH_IOU,
) -> MatchResult:
    """Greedily pair same-class boxes, strongest overlap first.

    Sorting by (-IoU, original index, enhanced index) makes the result
    deterministic: a tie between equal overlaps goes to the earlier detection
    on each side, so repeated runs on the same frame agree.
    """
    candidates: list[tuple[float, int, int]] = []
    for original_index, original_detection in enumerate(original):
        for enhanced_index, enhanced_detection in enumerate(enhanced):
            if original_detection.label != enhanced_detection.label:
                continue
            score = iou(original_detection.box, enhanced_detection.box)
            if score > threshold:
                candidates.append((-score, original_index, enhanced_index))
    candidates.sort()

    used_original: set[int] = set()
    used_enhanced: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for _, original_index, enhanced_index in candidates:
        if original_index in used_original or enhanced_index in used_enhanced:
            continue
        used_original.add(original_index)
        used_enhanced.add(enhanced_index)
        pairs.append((original_index, enhanced_index))

    return MatchResult(
        pairs=tuple(pairs),
        unmatched_original=tuple(i for i in range(len(original)) if i not in used_original),
        unmatched_enhanced=tuple(i for i in range(len(enhanced)) if i not in used_enhanced),
    )
