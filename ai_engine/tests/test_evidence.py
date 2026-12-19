from ai_engine.matching.matching import Detection, match_detections
from ai_engine.uncertainty.evidence import build_evidence


def box(left, top, right, bottom):
    return (left, top, right, bottom)


def test_original_only_loss_is_preserved_as_unverified_row():
    original = [Detection("car", box(100, 100, 200, 200), 0.8)]
    enhanced = []
    match = match_detections(original, enhanced)

    evidence = build_evidence(original, enhanced, [], match, set(), "light")

    assert len(evidence.objects) == 1
    row = evidence.objects[0]
    assert row["original"] == {"box": [100, 100, 200, 200], "confidence": 0.8}
    assert row["enhanced"] is None
    assert row["status"] == "unstable"
    assert row["track_id"] is None
    # Counts non-null views separately; an original-only row is unverified.
    assert evidence.original_objects == 1
    assert evidence.enhanced_objects == 0
    assert evidence.consistent_objects == 0
    assert evidence.unverified_objects == 1


def test_consistent_row_counts_once_while_both_views_are_counted():
    original = [Detection("car", box(100, 100, 200, 200), 0.78)]
    enhanced = [Detection("car", box(100, 100, 200, 200), 0.91)]
    match = match_detections(original, enhanced)

    evidence = build_evidence(original, enhanced, [7], match, set(), "dense")

    row = evidence.objects[0]
    assert row["status"] == "consistent"
    assert row["track_id"] == 7
    assert row["original"]["confidence"] == 0.78
    assert row["enhanced"]["confidence"] == 0.91
    assert evidence.original_objects == 1
    assert evidence.enhanced_objects == 1
    assert evidence.consistent_objects == 1
    assert evidence.unverified_objects == 0


def test_enhanced_only_track_is_persistent_only_when_in_persistent_set():
    enhanced = [Detection("person", box(320, 120, 350, 220), 0.73)]
    match = match_detections([], enhanced)

    unstable = build_evidence([], enhanced, [2], match, set(), "dense")
    persistent = build_evidence([], enhanced, [2], match, {2}, "dense")

    assert unstable.objects[0]["status"] == "unstable"
    assert unstable.objects[0]["original"] is None
    assert persistent.objects[0]["status"] == "persistent"
    assert persistent.unverified_objects == 1
    assert persistent.consistent_objects == 0


def test_higher_confidence_alone_cannot_make_enhanced_only_row_consistent():
    enhanced = [Detection("person", box(320, 120, 350, 220), 0.99)]
    match = match_detections([], enhanced)

    evidence = build_evidence([], enhanced, [2], match, set(), "clear")

    assert evidence.objects[0]["status"] == "unstable"
    assert evidence.consistent_objects == 0


def test_unknown_visibility_overrides_every_row_and_empty_list_is_valid():
    original = [Detection("car", box(100, 100, 200, 200), 0.9)]
    enhanced = [Detection("car", box(100, 100, 200, 200), 0.95)]
    match = match_detections(original, enhanced)

    evidence = build_evidence(original, enhanced, [1], match, set(), "unknown")

    assert evidence.objects[0]["status"] == "insufficient_visibility"
    assert evidence.consistent_objects == 0
    assert evidence.unverified_objects == 1

    empty = build_evidence([], [], [], match_detections([], []), set(), "unknown")
    assert empty.as_dict() == {
        "objects": [],
        "original_objects": 0,
        "enhanced_objects": 0,
        "consistent_objects": 0,
        "unverified_objects": 0,
    }


def test_mixed_frame_counts_and_row_order():
    original = [
        Detection("car", box(10, 10, 110, 110), 0.8),
        Detection("truck", box(400, 100, 500, 200), 0.6),
    ]
    enhanced = [
        Detection("person", box(300, 50, 340, 150), 0.7),
        Detection("car", box(12, 12, 112, 112), 0.9),
    ]
    match = match_detections(original, enhanced)
    # The enhanced-only person is enhanced index 0, so its track ID is 4.
    evidence = build_evidence(original, enhanced, [4, 5], match, {4}, "moderate")

    # Matched rows first (by enhanced index), then enhanced-only, then original-only.
    assert [(row["label"], row["status"]) for row in evidence.objects] == [
        ("car", "consistent"),
        ("person", "persistent"),
        ("truck", "unstable"),
    ]
    assert evidence.original_objects == 2
    assert evidence.enhanced_objects == 2
    assert evidence.consistent_objects == 1
    assert evidence.unverified_objects == 2
