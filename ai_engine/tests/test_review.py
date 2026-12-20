import numpy as np
import ai_engine
from ai_engine.uncertainty.review import CandidateReview
from ai_engine.matching.matching import Detection


def row(label, score, box=(100, 100, 122, 160), status="unstable"):
    return dict(label=label, track_id=None, original=None, status=status,
                enhanced={"box": box, "confidence": score})


def test_review_preserves_candidates_and_persistent_people():
    rows = [row("person", .4), row("car", .62, (1, 110, 639, 359)),
            row("person", .39, status="persistent"), row("car", .91)]
    result = CandidateReview().split({"objects": rows}, 640, 360)
    assert result["objects"] == rows[2:]
    assert result["enhanced_objects"] == result["unverified_objects"] == 2
    assert [v["review_reason"] for v in result["review_objects"]] == [
        "weak_person_evidence", "possible_foreground"]


def test_recent_support_expires_and_is_session_local():
    gate = CandidateReview()
    gate.split({"objects": [row("person", .8)]}, 640, 360)
    weak = {"objects": [row("person", .4)]}
    assert gate.split(weak, 640, 360)["objects"]
    assert CandidateReview().split(weak, 640, 360)["review_objects"]
    for _ in range(4):
        gate.split({"objects": []}, 640, 360)
    assert gate.split(weak, 640, 360)["review_objects"]


def test_distant_recovery_needs_matching_anchor():
    car = Detection("car", (13, 18, 36, 41), .28)
    assert not ai_engine._recover_small([car], [], 640, 360)
    history = [[Detection("car", (12, 18, 35, 41), .72)]]
    assert ai_engine._recover_small([car], history, 640, 360) == [car]
    assert not ai_engine._recover_small([Detection("truck", car.box, .28)], history, 640, 360)


def test_identical_views_use_one_inference(monkeypatch):
    calls = []
    def detect(image):
        calls.append(1)
        return []
    monkeypatch.setattr(ai_engine, "detect", detect)
    image = np.zeros((360,640,3), np.uint8)
    try:
        ai_engine.analyze("same", 0, image, image.copy(), "clear")
        assert len(calls) == 1
    finally:
        ai_engine.reset("same")


def test_recall_guard_recovers_people_and_repeated_distant_vehicles():
    from ai_engine.uncertainty.review import RecallGuard
    guard = RecallGuard()
    gate = CandidateReview()
    person = row("person", .435, (279, 197, 291, 232))
    car = row("truck", .42, (326, 161, 341, 176))
    marker = row("person", .44, (200, 130, 210, 151))
    first = gate.split({"objects": [person, marker, car]}, 640, 360)
    guard.apply(first, 360)
    assert first["objects"] == [person]
    assert first["enhanced_objects"] == first["unverified_objects"] == 1
    assert len(first["review_objects"]) == 2
    second = gate.split({"objects": [car]}, 640, 360)
    guard.apply(second, 360)
    assert second["objects"] == [car]
    assert not second["review_objects"]
