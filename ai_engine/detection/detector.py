"""Run YOLOv8n once per view and return contract boxes in source pixels.

The model is loaded lazily so importing this module never downloads weights or
requires Ultralytics. The first call loads ``yolov8n.pt`` (or the path set with
``configure``) and every later call reuses the same weights.
"""

from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from typing import Sequence

import cv2
import numpy as np

from ai_engine.config import (
    COCO_CLASS_IDS,
    DETECTION_CONFIDENCE,
    DETECTION_NMS_IOU,
    DETECTION_SIZE,
    LABELS,
    LETTERBOX_FILL,
)
from ai_engine.matching.matching import Detection

_MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
_MODEL = None
_MODEL_PATH = os.environ.get("FROSTSIGHT_AI_MODEL") or str(_MODELS_DIR / "yolov8n.pt")
_MODEL_LOCK = Lock()


def configure(model_path: str | os.PathLike[str]) -> None:
    """Select a different weight file and drop the cached model."""
    global _MODEL, _MODEL_PATH
    with _MODEL_LOCK:
        _MODEL = None
        _MODEL_PATH = str(model_path)


def warmup() -> None:
    """Load the model ahead of the first frame, outside a live session."""
    _model()


def _model():
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            try:
                from ultralytics import YOLO
            except ImportError as exc:  # pragma: no cover - environment check
                raise RuntimeError(
                    "The AI engine needs Ultralytics. Install ai_engine/requirements.txt "
                    "into the environment that runs the backend."
                ) from exc
            Path(_MODEL_PATH).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
            import torch
            if not torch.cuda.is_available():
                torch.set_num_threads(min(torch.get_num_threads(), 2))
            _MODEL = YOLO(_MODEL_PATH)
        return _MODEL


def letterbox(image: np.ndarray, size: int = DETECTION_SIZE) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Pad a frame to a square input, returning the image, scale and (left, top)."""
    height, width = image.shape[:2]
    ratio = min(size / height, size / width)
    new_width, new_height = round(width * ratio), round(height * ratio)
    resized = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
    top, left = (size - new_height) // 2, (size - new_width) // 2
    padded = np.full((size, size, 3), LETTERBOX_FILL, dtype=np.uint8)
    padded[top : top + new_height, left : left + new_width] = resized
    return padded, ratio, (left, top)


def unletterbox(box: Sequence[float], ratio: float, pad: tuple[int, int]) -> tuple[float, float, float, float]:
    """Map a padded-space box back to source pixels."""
    left, top = pad
    return (
        (box[0] - left) / ratio,
        (box[1] - top) / ratio,
        (box[2] - left) / ratio,
        (box[3] - top) / ratio,
    )


def clip_box(box: Sequence[float], width: int, height: int) -> tuple[int, int, int, int] | None:
    """Round and clamp a box to the frame; drop degenerate boxes."""
    left = int(round(min(max(box[0], 0.0), width)))
    top = int(round(min(max(box[1], 0.0), height)))
    right = int(round(min(max(box[2], 0.0), width)))
    bottom = int(round(min(max(box[3], 0.0), height)))
    if right <= left or bottom <= top:
        return None
    return left, top, right, bottom


def to_detections(
    boxes: Sequence[Sequence[float]],
    confidences: Sequence[float],
    class_ids: Sequence[float],
    ratio: float,
    pad: tuple[int, int],
    width: int,
    height: int,
) -> list[Detection]:
    """Convert padded model output into clipped contract detections."""
    detections: list[Detection] = []
    for box, confidence, class_id in zip(boxes, confidences, class_ids):
        label = LABELS.get(int(class_id))
        if label is None:
            continue
        clipped = clip_box(unletterbox(box, ratio, pad), width, height)
        if clipped is None:
            continue
        detections.append(Detection(label=label, box=clipped, confidence=float(confidence)))
    return detections


def detect(image: np.ndarray, *, threshold: float = DETECTION_CONFIDENCE) -> list[Detection]:
    """Return contract detections for one uint8 BGR frame without mutating it."""
    if not isinstance(image, np.ndarray) or image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise TypeError("Expected a uint8 BGR image")

    height, width = image.shape[:2]
    padded, ratio, pad = letterbox(image)
    results = _model().predict(
        padded,
        imgsz=DETECTION_SIZE,
        conf=threshold,
        iou=DETECTION_NMS_IOU,
        classes=list(COCO_CLASS_IDS),
        verbose=False,
    )
    boxes = results[0].boxes
    if boxes is None or len(boxes) == 0:
        return []
    return to_detections(
        boxes.xyxy.cpu().numpy(),
        boxes.conf.cpu().numpy(),
        boxes.cls.cpu().numpy(),
        ratio,
        pad,
        width,
        height,
    )
