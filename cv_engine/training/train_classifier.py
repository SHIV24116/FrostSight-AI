"""Train the four-level fog model from prepare_dataset.py output.

From the project root, run
    py -m cv_engine.training.train_classifier data/features.csv fog_v1.joblib
"""

import argparse
import csv
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
from random import Random

from cv_engine.config import EXTENDED_FEATURE_NAMES, FEATURE_NAMES, FOREST_TREES, RANDOM_SEED

_LABELS = ("clear", "light", "moderate", "dense")
_TEST_FRACTION = 0.20


def _read_data(path: Path, names=FEATURE_NAMES):
    """Return aligned feature rows, labels and camera/video IDs."""
    features, labels, groups = [], [], []
    reserved = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames or []
        required = {"label", "group_id", *names}
        if not required.issubset(columns) or len(columns) != len(set(columns)):
            raise ValueError("Missing or duplicate columns. Use prepare_dataset.py output.")

        for row in reader:
            where = f"{path} line {reader.line_num}"
            label = (row["label"] or "").strip().lower()
            group = (row["group_id"] or "").strip()
            if not group or None in row:
                raise ValueError(f"{where}: missing group_id or extra fields")
            if label == "unknown":
                reserved += 1
                continue
            if label not in _LABELS:
                raise ValueError(f"{where}: invalid label {label!r}")

            # Only the configured measurements go into the forest.
            values = [float(row[name] or "nan") for name in names]
            if not all(isfinite(value) for value in values):
                raise ValueError(f"{where}: missing or non-finite feature")
            features.append(values)
            labels.append(label)
            groups.append(group)

    print(f"Reserved {reserved} unknown rows for separate reliability checks.")
    return features, labels, groups


def _split_groups(labels, groups):
    """Find a reproducible holdout without using any model scores."""
    by_group = defaultdict(Counter)
    for label, group in zip(labels, groups, strict=True):
        by_group[group][label] += 1

    for label in _LABELS:
        if sum(label in counts for counts in by_group.values()) < 2:
            raise ValueError(f"Need {label} examples from at least two distinct groups.")

    # Try several group orders because cameras can have very different sizes.
    rng = Random(RANDOM_SEED)
    order = sorted(by_group)
    totals = Counter(labels)
    best_groups = None
    best_gap = float("inf")
    for _ in range(100):
        rng.shuffle(order)
        held = Counter()
        for end, group in enumerate(order, start=1):
            held.update(by_group[group])
            if any(held[k] == totals[k] for k in _LABELS):
                break  # Adding groups cannot restore a missing training class.
            if all(held[k] > 0 for k in _LABELS):
                gap = abs(sum(held.values()) / len(labels) - _TEST_FRACTION)
                if gap < best_gap:
                    best_gap = gap
                    best_groups = set(order[:end])

    if best_groups is None:
        raise ValueError("No valid split found in 100 trials. Check class coverage by group.")

    train, test = [], []
    for index, group in enumerate(groups):
        if group in best_groups:
            test.append(index)
        else:
            train.append(index)
    return train, test


def train_classifier(dataset: Path, output: Path, *, calibrate=False) -> None:
    """Fit once on training groups, evaluate on unseen groups and save that model."""
    import joblib
    import sklearn
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, classification_report, f1_score

    if output.exists():
        raise FileExistsError(f"Choose a new model filename: {output}")

    with dataset.open(encoding="utf-8-sig", newline="") as file:
        columns = next(csv.reader(file), [])
    names = EXTENDED_FEATURE_NAMES if set(EXTENDED_FEATURE_NAMES) <= set(columns) else FEATURE_NAMES
    features, labels, groups = _read_data(dataset, names)
    train, test = _split_groups(labels, groups)
    calibration = []
    if calibrate:
        # Hold out whole cameras independently from the final evaluation set.
        fit, held = _split_groups([labels[i] for i in train], [groups[i] for i in train])
        calibration = [train[i] for i in held]
        train = [train[i] for i in fit]
    print(f"Training rows: {len(train)}, test rows: {len(test)}")

    model = RandomForestClassifier(n_estimators=FOREST_TREES, random_state=RANDOM_SEED)
    model.fit([features[i] for i in train], [labels[i] for i in train])

    temperature = 1.0
    if calibration:
        import numpy as np
        from sklearn.metrics import log_loss
        p = model.predict_proba([features[i] for i in calibration])
        def loss(t):
            scaled = np.maximum(p, 1e-9) ** (1 / t)
            return log_loss([labels[i] for i in calibration], scaled / scaled.sum(axis=1, keepdims=True),
                            labels=model.classes_)
        temperature = min((1., .75, 1.25, 1.5, 2., 3.), key=loss)
        print(f"Calibration rows: {len(calibration)}, temperature: {temperature}")
    actual = [labels[i] for i in test]
    predicted = model.predict([features[i] for i in test])
    metrics = {
        "accuracy": accuracy_score(actual, predicted),
        "macro_f1": f1_score(actual, predicted, average="macro"),
    }
    print(classification_report(actual, predicted, labels=list(_LABELS), zero_division=0))
    print(f"Accuracy: {metrics['accuracy']:.3f}, macro F1: {metrics['macro_f1']:.3f}")

    # The prediction module will need the same input order and model format.
    bundle = {
        "format_version": 1,
        "sklearn_version": sklearn.__version__,
        "feature_names": names,
        "temperature": temperature,
        "calibration_groups": sorted({groups[i] for i in calibration}),
        "labels": _LABELS,
        "model": model,
        "test_groups": sorted({groups[i] for i in test}),
        "metrics": metrics,
    }
    with output.open("xb") as file:
        joblib.dump(bundle, file)
    print(f"Saved model to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate the fog classifier.")
    parser.add_argument("dataset", type=Path, help="CSV from prepare_dataset.py")
    parser.add_argument("output", type=Path, help="New .joblib file in an existing directory")
    parser.add_argument("--calibrate", action="store_true", help="Reserve separate groups for probability calibration")
    args = parser.parse_args()
    try:
        train_classifier(args.dataset, args.output, calibrate=args.calibrate)
    except (ImportError, OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
