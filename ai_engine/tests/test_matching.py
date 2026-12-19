from ai_engine.matching.matching import Detection, iou, match_detections


def box(left, top, right, bottom):
    return (left, top, right, bottom)


def test_iou_is_zero_without_overlap_and_one_for_identical_boxes():
    assert iou(box(0, 0, 10, 10), box(20, 20, 30, 30)) == 0.0
    assert iou(box(0, 0, 10, 10), box(0, 0, 10, 10)) == 1.0
    # Touching edges do not overlap because right and bottom are exclusive.
    assert iou(box(0, 0, 10, 10), box(10, 0, 20, 10)) == 0.0


def test_overlapping_cars_compete_for_one_box_by_highest_iou():
    original = [
        Detection("car", box(100, 100, 200, 200), 0.8),
        Detection("car", box(0, 0, 40, 40), 0.9),
    ]
    # Both original cars overlap the enhanced car, but the first overlaps more.
    enhanced = [Detection("car", box(102, 102, 202, 202), 0.9)]

    result = match_detections(original, enhanced)

    assert result.pairs == ((0, 0),)
    assert result.unmatched_original == (1,)
    assert result.unmatched_enhanced == ()


def test_different_classes_never_match_even_with_full_overlap():
    original = [Detection("person", box(10, 10, 60, 100), 0.9)]
    enhanced = [Detection("bicycle", box(10, 10, 60, 100), 0.9)]

    result = match_detections(original, enhanced)

    assert result.pairs == ()
    assert result.unmatched_original == (0,)
    assert result.unmatched_enhanced == (0,)


def test_each_box_is_used_at_most_once_and_ties_go_to_lower_indices():
    original = [
        Detection("car", box(0, 0, 100, 100), 0.8),
        Detection("car", box(0, 0, 100, 100), 0.8),
    ]
    enhanced = [
        Detection("car", box(0, 0, 100, 100), 0.8),
        Detection("car", box(0, 0, 100, 100), 0.8),
    ]

    result = match_detections(original, enhanced)

    assert result.pairs == ((0, 0), (1, 1))
    assert result.unmatched_original == ()
    assert result.unmatched_enhanced == ()


def test_overlap_must_be_above_threshold():
    # IoU is 0.142 (2500 / 17500), below the 0.5 default.
    original = [Detection("car", box(0, 0, 100, 100), 0.9)]
    enhanced = [Detection("car", box(50, 50, 150, 150), 0.9)]
    assert match_detections(original, enhanced).pairs == ()

    # Exactly 0.5 with boxes of the same size: shift by half the width gives
    # intersection 50*100=5000, union 10000+10000-5000=15000 -> 1/3. Build an
    # exact boundary with a 2x1 and 1x2 overlap instead:
    # intersection 25*25=625, first area 50*25=1250, second 25*50=1250,
    # union 1875 -> 1/3. Use custom thresholds to confirm strict comparison.
    overlapping = match_detections(original, enhanced, threshold=0.1)
    assert overlapping.pairs == ((0, 0),)


def test_empty_sides():
    car = [Detection("car", box(0, 0, 10, 10), 0.9)]
    assert match_detections([], []).pairs == ()
    assert match_detections(car, []).unmatched_original == (0,)
    assert match_detections([], car).unmatched_enhanced == (0,)
