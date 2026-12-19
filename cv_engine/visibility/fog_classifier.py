"""Predict fog severity from an original BGR frame using a trusted local model."""

from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.utils.validation import check_is_fitted

from cv_engine.config import AUTO_POLICY, FEATURE_NAMES
from cv_engine.visibility.feature_extractor import extract_features

# Unknown is a quality warning, never a class learned by the forest.
_FOG_LEVELS = set(AUTO_POLICY) - {"unknown"}


class FogClassifier:
    """Create once per worker, then call predict on each sampled original frame."""

    def __init__(self, model_path: str | Path) -> None:
        # Load only trusted training output. Joblib can execute code during loading.
        bundle = joblib.load(model_path)
        if not isinstance(bundle, dict) or bundle.get("format_version") != 1:
            raise ValueError("Expected a version 1 FrostSight model bundle")
        if bundle.get("sklearn_version") != sklearn.__version__:
            raise ValueError("Use the training scikit-learn version or retrain the model")
        if bundle.get("feature_names") != FEATURE_NAMES:
            raise ValueError("Model feature names or order differ from config.py")
        if set(bundle.get("labels", ())) != _FOG_LEVELS:
            raise ValueError("Model labels do not match the enhancement policy")

        # Check the fitted forest itself as well as its accompanying metadata.
        model = bundle.get("model")
        if not isinstance(model, RandomForestClassifier):
            raise ValueError("Expected a RandomForestClassifier in the bundle")
        check_is_fitted(model)
        if model.n_features_in_ != len(FEATURE_NAMES) or set(model.classes_) != _FOG_LEVELS:
            raise ValueError("Fitted forest has unexpected input dimensions or classes")
        self._model = model

    # Provisional cutoffs on the 0-255 scale. Validate against dense fog and
    # labelled unknown footage before relying on these for camera alerts.
    MIN_MEAN_INTENSITY = 5.0
    MIN_CONTRAST = 1.0

    def predict(self, frame: np.ndarray) -> str:
        """Return clear, light, moderate, dense or unknown for one original frame."""
        # Reuse training preprocessing, including its dtype and shape checks.
        features = extract_features(frame)

        # A near-black or almost uniform view carries little usable evidence.
        if frame.mean() < self.MIN_MEAN_INTENSITY or features["contrast"] < self.MIN_CONTRAST:
            return "unknown"

        # Scikit-learn expects a batch of rows, even for a single frame.
        row = [features[name] for name in FEATURE_NAMES]
        return str(self._model.predict([row])[0])
