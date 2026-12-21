# Computer vision engine

[CVPipeline](pipeline.py) runs locally inside FastAPI. Each session has its own visibility smoothing and adaptive enhancement state. Both the original and processed image go to the [AI engine](../ai_engine/README.md) when visibility is usable.

| Stage | Implementation |
| --- | --- |
| Capture | [Frame extractor](capture/frame_extractor.py) samples a video or local camera and keeps source timing. |
| Visibility | [Feature extraction](visibility/feature_extractor.py) and [classification](visibility/fog_classifier.py) supply the fog estimate. |
| Enhancement | [The policy](enhancement/enhancement_policy.py) selects the original, CLAHE or Dark Channel Prior processing. |
| Training | [Training workflow](training/README.md) describes dataset preparation and evaluation. |

Follow the [local setup](../README.md#run-locally) to use the included [model](models/fog_v2.joblib). Use `FROSTSIGHT_ENGINE_MODE=cv` to run without object detection. CV-only mode can still generate visibility alerts. Disable [AWS delivery](../backend/aws/README.md#connect-the-local-backend) for offline tests.

The vision module does not upload frames. The backend evaluates [event rules](../contracts/README.md#event-rules) against the source timeline and sends evidence only for emitted events.

[Integration tests](../backend/tests/test_cv_integration.py) · [Evaluation limits](../README.md#evaluation-and-limits)
