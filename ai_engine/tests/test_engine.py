"""Exercise the public analyze/reset surface with a stubbed detector.

The real detector is covered separately by test_detection.py and the optional
smoke test; here we control detections so the frame contract is deterministic.
"""

import numpy as np
import pytest

import ai_engine
from ai_engine.matching.matching import Detection


@pytest.fixture
def image():
    return np.zeros((360, 640, 3), dtype=np.uint8)


def car(left=100, top=150, right=240, bottom=260, confidence=0.9):
    return Detection("car", (left, top, right, bottom), confidence)


def person(confidence=0.8):
    return Detection("person", (320, 120, 350, 220), confidence)


@pytest.fixture
def stub_detector(monkeypatch):
    calls = {"original": [], "enhanced": []}

    def fake_detect(image):
        # The stub keys off a pixel marker so one callable serves both views.
        if image[0, 0, 0] == 1:
            return list(calls["enhanced"])
        return list(calls["original"])

    monkeypatch.setattr("ai_engine.detect", fake_detect)
    return calls


def marked(image, value):
    copy = image.copy()
    copy[0, 0, 0] = value
    return copy


def test_analyze_returns_contract_fields_for_a_matched_pair(image, stub_detector):
    stub_detector["original"].extend([car(confidence=0.78)])
    stub_detector["enhanced"].extend([car(102, 151, 242, 261, confidence=0.91)])

    result = ai_engine.analyze("S1", 0, image, marked(image, 1), "dense")

    assert set(result) == {
        "objects",
        "original_objects",
        "enhanced_objects",
        "consistent_objects",
        "unverified_objects",
    }
    assert result["consistent_objects"] == 1
    assert result["objects"][0]["status"] == "consistent"
    assert result["objects"][0]["original"]["confidence"] == 0.78
    assert result["objects"][0]["enhanced"]["confidence"] == 0.91
    # Contract boxes are ints in source pixels.
    assert all(isinstance(value, int) for value in result["objects"][0]["enhanced"]["box"])


def test_analyze_does_not_mutate_inputs(image, stub_detector):
    original = image.copy()
    enhanced = marked(image, 1)
    before_original, before_enhanced = original.copy(), enhanced.copy()

    ai_engine.analyze("S1", 0, original, enhanced, "clear")

    assert np.array_equal(original, before_original)
    assert np.array_equal(enhanced, before_enhanced)


def test_person_becomes_persistent_on_the_fifth_of_five_frames(image, stub_detector):
    statuses = []
    for frame_id in range(5):
        stub_detector["original"].clear()
        stub_detector["enhanced"][:] = [person()]
        result = ai_engine.analyze("S-person", frame_id, image, marked(image, 1), "dense")
        statuses.append(result["objects"][0]["status"])

    assert statuses == ["unstable", "unstable", "unstable", "unstable", "persistent"]


def test_reset_clears_persistence_history(image, stub_detector):
    stub_detector["enhanced"][:] = [person()]
    for frame_id in range(4):
        ai_engine.analyze("S-reset", frame_id, image, marked(image, 1), "dense")

    ai_engine.reset("S-reset")
    result = ai_engine.analyze("S-reset", 4, image, marked(image, 1), "dense")

    assert result["objects"][0]["status"] == "unstable"


def test_sessions_do_not_share_tracking_state(image, stub_detector):
    stub_detector["enhanced"][:] = [person()]
    for frame_id in range(4):
        ai_engine.analyze("S-a", frame_id, image, marked(image, 1), "dense")

    other = ai_engine.analyze("S-b", 0, image, marked(image, 1), "dense")

    assert other["objects"][0]["status"] == "unstable"
    ai_engine.reset("S-a")
    ai_engine.reset("S-b")


def test_unknown_visibility_skips_detection_and_reports_zero_counts(image, stub_detector):
    stub_detector["original"].extend([car()])
    stub_detector["enhanced"].extend([car()])

    result = ai_engine.analyze("S-unknown", 0, image, marked(image, 1), "unknown")

    # Unusable frames carry no evidence, so no detector ran and nothing is claimed.
    assert result == {
        "objects": [],
        "original_objects": 0,
        "enhanced_objects": 0,
        "consistent_objects": 0,
        "unverified_objects": 0,
    }
    ai_engine.reset("S-unknown")


def test_unknown_visibility_counts_as_a_miss_in_the_persistence_window(image, stub_detector):
    stub_detector["enhanced"][:] = [person()]
    for frame_id in range(4):
        ai_engine.analyze("S-blocked", frame_id, image, marked(image, 1), "dense")

    # The unknown frame is processed as a miss, which keeps the window full at
    # five frames; the next dense hit is four of five with the current frame
    # included, so the contract still calls it persistent.
    ai_engine.analyze("S-blocked", 4, image, marked(image, 1), "unknown")
    result = ai_engine.analyze("S-blocked", 5, image, marked(image, 1), "dense")

    assert result["objects"][0]["status"] == "persistent"
    ai_engine.reset("S-blocked")


def test_unknown_block_prevents_persistence_when_misses_are_enough(image, stub_detector):
    stub_detector["enhanced"][:] = [person()]
    for frame_id in range(2):
        ai_engine.analyze("S-gap", frame_id, image, marked(image, 1), "dense")

    # Two unknown frames leave only three hits in the last five.
    ai_engine.analyze("S-gap", 2, image, marked(image, 1), "unknown")
    ai_engine.analyze("S-gap", 3, image, marked(image, 1), "unknown")
    result = ai_engine.analyze("S-gap", 4, image, marked(image, 1), "dense")

    assert result["objects"][0]["status"] == "unstable"
    ai_engine.reset("S-gap")


def test_empty_frames_return_zero_counts(image, stub_detector):
    result = ai_engine.analyze("S-empty", 0, image, marked(image, 1), "clear")

    assert result == {
        "objects": [],
        "original_objects": 0,
        "enhanced_objects": 0,
        "consistent_objects": 0,
        "unverified_objects": 0,
    }
    ai_engine.reset("S-empty")


def test_invalid_inputs_raise_clear_errors(image, stub_detector):
    with pytest.raises(ValueError):
        ai_engine.analyze("", 0, image, image, "clear")
    with pytest.raises(ValueError):
        ai_engine.analyze("S1", -1, image, image, "clear")
    with pytest.raises(ValueError):
        ai_engine.analyze("S1", 0, image, image, "foggy")
    with pytest.raises(TypeError):
        ai_engine.analyze("S1", 0, image.astype(np.float32), image, "clear")
