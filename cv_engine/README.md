# Member 1 · Computer Vision

Supply frames and visibility estimates to Member 3. Start with a local road clip and inspect paired frames without a server.

Read the [team plan](../README.md) and [v1 interfaces](../contracts/README.md) first. Work through these folders in order and add tests as you go.

- [capture](capture/README.md) — Plan capture.py with OpenCV VideoCapture for a local webcam index or uploaded video path.
- [visibility](visibility/README.md) — Plan features.py and classifier.py.
- [enhancement](enhancement/README.md) — Plan clahe.py, dark_channel.py and policy.py.
- [training](training/README.md) — Plan prepare_dataset.py and train_classifier.py.
- [tests](tests/README.md) — Exercise clear, light, moderate, dense and blocked inputs.

Before integration, document your setup, dependency versions, test command and a sample result here. Keep module-specific dependencies in this folder.
