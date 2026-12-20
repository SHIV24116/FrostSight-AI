# Computer Vision · training

Plan prepare_dataset.py and train_classifier.py. Record source, licence, label and ordered features per row. Aim for 200–300 images per fog category plus rain, darkness and obstruction controls. Split by camera or video before fitting. Version the model with the feature order. Keep data and weights local.

[Member 1 checklist](../README.md)


## Training a candidate model

Keep evaluation clips and related sources out of the training manifest. Use
independently labeled originals with camera or video group IDs. Include
daylight, night, snow, rain, glare, fog and genuine unusable inputs. Label
visibility separately from weather. Keep unknown samples for quality testing.

```powershell
python -m cv_engine.training.prepare_dataset data/labels.csv data/features_extended.csv
python -m cv_engine.training.train_classifier data/features_extended.csv cv_engine/models/candidate.joblib --calibrate
```

New tables add luminance, shadow and highlight fractions, and lower-half
contrast and edge density. Five-feature tables and existing model bundles still
work. Calibration needs separate training, calibration and test groups with
each class represented. Review per-class recall, calibration error and unknown
rates by lighting and weather before changing FROSTSIGHT_MODEL_PATH.
