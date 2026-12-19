import numpy as np

from ai_engine.detection.detector import clip_box, letterbox, to_detections, unletterbox


def test_letterbox_pads_to_a_square_and_unletterbox_round_trips():
    image = np.zeros((360, 640, 3), dtype=np.uint8)

    padded, ratio, pad = letterbox(image, size=640)

    assert padded.shape == (640, 640, 3)
    assert ratio == 1.0
    assert pad == (0, 140)  # 360 tall in a 640 square leaves 140 px top and bottom

    box = (100.0, 150.0, 240.0, 260.0)
    padded_box = (box[0] + pad[0], box[1] + pad[1], box[2] + pad[0], box[3] + pad[1])
    restored = unletterbox(padded_box, ratio, pad)
    assert restored == box


def test_letterbox_scales_smaller_inputs_and_keeps_padding_fill():
    image = np.zeros((180, 320, 3), dtype=np.uint8)
    padded, ratio, pad = letterbox(image, size=640)
    assert padded.shape == (640, 640, 3)
    assert ratio == 2.0
    assert pad == (0, 140)
    assert np.all(padded[:140] == 114) and np.all(padded[-140:] == 114)


def test_unletterbox_undoes_scale_and_padding():
    ratio, pad = 2.0, (10, 20)
    restored = unletterbox((110.0, 120.0, 210.0, 220.0), ratio, pad)
    assert restored == (50.0, 50.0, 100.0, 100.0)


def test_clip_box_clamps_to_frame_and_drops_degenerate_boxes():
    assert clip_box((-10, -5, 700, 400), 640, 360) == (0, 0, 640, 360)
    assert clip_box((650, 10, 700, 100), 640, 360) is None
    assert clip_box((10, 10, 10, 100), 640, 360) is None
    assert clip_box((10.4, 10.6, 20.5, 30.4), 640, 360) == (10, 11, 20, 30)


def test_to_detections_skips_unknown_classes_and_clips_boxes():
    boxes = [
        (110.0, 190.0, 250.0, 300.0),  # car, valid after unletterbox
        (0.0, 0.0, 1.0, 1.0),          # person, degenerate after rounding
    ]
    confidences = [0.9, 0.8]
    class_ids = [2.0, 0.0]  # car, person
    detections = to_detections(boxes, confidences, class_ids, 1.0, (0, 140), 640, 360)

    assert len(detections) == 1
    assert detections[0].label == "car"
    assert detections[0].box == (110, 50, 250, 160)
    assert detections[0].confidence == 0.9

    # Classes outside the contract are dropped even with high confidence.
    assert to_detections([(10, 10, 100, 100)], [0.99], [56.0], 1.0, (0, 0), 640, 360) == []
