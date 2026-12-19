import pytest

pytest.importorskip("ultralytics")

from ai_engine.matching.matching import Detection
from ai_engine.tracking.tracker import SessionTracker


def box(left, top, right, bottom):
    return (left, top, right, bottom)


def person(left=100, top=100, right=150, bottom=250, confidence=0.9):
    return Detection("person", box(left, top, right, bottom), confidence)


def test_persistence_requires_a_full_window_and_four_of_five_hits():
    tracker = SessionTracker()
    hits = [1, 1, 0, 1, 1]

    persistent_by_step = []
    for hit in hits:
        detections = [person()] if hit else []
        track_ids = tracker.update(detections)
        # A miss is not a hit: the history window records False for that frame.
        enhanced_only = {track_id for track_id in track_ids if track_id is not None}
        persistent = tracker.record(track_ids, enhanced_only)
        persistent_by_step.append(bool(persistent))

    # Window at step 5 is [T, T, F, T, T]: four hits, so persistence starts here.
    assert persistent_by_step == [False, False, False, False, True]


def test_five_frame_window_rejects_three_hits():
    tracker = SessionTracker()
    # Three hits out of five is below the four-hit threshold.
    sequence = [1, 1, 0, 0, 1]
    for step, hit in enumerate(sequence):
        track_ids = tracker.update([person()] if hit else [])
        enhanced_only = {track_id for track_id in track_ids if track_id is not None}
        persistent = tracker.record(track_ids, enhanced_only)
        assert persistent == set(), f"step {step}"


def test_different_people_are_never_combined_to_reach_persistence():
    tracker = SessionTracker()
    # Person A appears twice on the left, then person B appears twice far
    # to the right. Each track has its own history window.
    boxes = [
        person(20, 100, 70, 250),
        person(22, 101, 72, 251),
        person(500, 100, 550, 250),
        person(502, 101, 552, 251),
        person(504, 102, 554, 252),
    ]
    all_persistent: set[int] = set()
    for frame_boxes in boxes:
        track_ids = tracker.update([frame_boxes])
        enhanced_only = {track_id for track_id in track_ids if track_id is not None}
        all_persistent |= tracker.record(track_ids, enhanced_only)

    # Person B only has three frames in its own history, so neither track
    # can reach four hits in a full five-frame window yet.
    assert all_persistent == set()
