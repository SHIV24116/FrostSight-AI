# AI Engine · detection

`detector.py` loads YOLOv8n once and runs both views with identical settings. Confidence starts at 0.35 for COCO IDs 0, 1, 2, 3, 5, 7. Letterboxing is undone and boxes are clipped to source pixels. Annotations never enter the pixels.

`detect(image)` returns `Detection(label, box, confidence)` rows from `matching/matching.py`. `warmup()` and `configure(path)` load the model or select another weight file. The model is loaded lazily so importing the package is cheap.

[Member 2 checklist](../README.md)
