"""
TruthLens AI - Supplementary ML Claim Signal Predictor
======================================================
Provides lazy-loaded inference using the LIAR-trained LinearSVC classifier.

Important constraints:
- Supplementary signal only (26.44% 6-class test accuracy on LIAR).
- Must NEVER be used as the final truth verdict or confidence override.
- LinearSVC does not produce calibrated probabilities; raw decision margins
  are never presented as probabilities.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Path to trained model files
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "colab_best_model"

REQUIRED_ARTIFACT_FILES = (
    "best_svm.pkl",
    "tfidf_tuned.pkl",
    "subject_encoder.pkl",
    "speaker_encoder.pkl",
)

VALID_LIAR_LABELS = (
    "pants-fire",
    "false",
    "barely-true",
    "half-true",
    "mostly-true",
    "true",
)

SUPPLEMENTARY_DISCLAIMER = (
    "Experimental supplementary signal from a LinearSVC baseline trained on the LIAR "
    "political dataset (26.44% 6-class test accuracy). For exploratory context only; "
    "not used to determine the final verdict or confidence score."
)

_MODEL_LOCK = threading.Lock()
_CACHED_ARTIFACTS: Optional[Dict[str, Any]] = None
_LOAD_ERROR: Optional[str] = None


def reset_model_cache() -> None:
    """Clears cached ML artifacts and load errors (primarily for unit testing)."""
    global _CACHED_ARTIFACTS, _LOAD_ERROR
    with _MODEL_LOCK:
        _CACHED_ARTIFACTS = None
        _LOAD_ERROR = None


def _load_metadata(model_dir: Path) -> Dict[str, Any]:
    """Loads optional model metadata JSON with safe defaults."""
    defaults: Dict[str, Any] = {
        "algorithm": "LinearSVC",
        "dataset": "LIAR",
        "test_accuracy": 0.2644,
    }
    meta_path = model_dir / "model_metadata.json"
    if not meta_path.exists():
        return defaults
    try:
        with meta_path.open("r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if isinstance(loaded, dict):
            defaults.update(loaded)
    except Exception as exc:
        logger.warning(f"Could not read model_metadata.json: {exc}")
    return defaults


def _load_artifacts(model_dir: Optional[Path] = None) -> Dict[str, Any]:
    """
    Lazily loads and caches the trained LinearSVC model, TF-IDF vectorizer,
    and categorical encoders. Raises RuntimeError on failure.
    """
    global _CACHED_ARTIFACTS, _LOAD_ERROR

    target_dir = model_dir or MODEL_DIR

    with _MODEL_LOCK:
        if _CACHED_ARTIFACTS is not None and model_dir is None:
            return _CACHED_ARTIFACTS
        if _LOAD_ERROR is not None and model_dir is None:
            raise RuntimeError(_LOAD_ERROR)

        try:
            import joblib
            import pandas as pd  # noqa: F401 - required at transform time
            from scipy.sparse import hstack  # noqa: F401 - required at transform time

            missing = [f for f in REQUIRED_ARTIFACT_FILES if not (target_dir / f).exists()]
            if missing:
                raise FileNotFoundError(
                    f"Missing ML model artifact(s) in {target_dir}: {', '.join(missing)}"
                )

            artifacts = {
                "model": joblib.load(target_dir / "best_svm.pkl"),
                "tfidf": joblib.load(target_dir / "tfidf_tuned.pkl"),
                "subject_encoder": joblib.load(target_dir / "subject_encoder.pkl"),
                "speaker_encoder": joblib.load(target_dir / "speaker_encoder.pkl"),
                "metadata": _load_metadata(target_dir),
            }

            if model_dir is None:
                _CACHED_ARTIFACTS = artifacts
                _LOAD_ERROR = None

            logger.info("TruthLens supplementary ML model loaded successfully.")
            return artifacts
        except Exception as exc:
            err_msg = f"Failed to load ML artifacts: {type(exc).__name__}: {exc}"
            logger.warning(err_msg)
            if model_dir is None:
                _LOAD_ERROR = err_msg
            raise RuntimeError(err_msg) from exc


def _resolve_category(value: Optional[str], encoder: Any, fallback: str = "Other") -> str:
    """
    Safely maps an arbitrary subject or speaker string to a known encoder category,
    handling None, empty strings, whitespace, case differences, and slug formatting,
    falling back safely to 'Other' (or the first known category).
    """
    categories = []
    if hasattr(encoder, "categories_") and len(encoder.categories_) > 0:
        categories = [str(c) for c in encoder.categories_[0]]

    safe_fallback = fallback if (not categories or fallback in categories) else categories[0]

    if not isinstance(value, str):
        return safe_fallback

    cleaned = value.strip()
    if not cleaned:
        return safe_fallback

    if cleaned in categories:
        return cleaned

    lower_map = {c.lower(): c for c in categories}
    lowered = cleaned.lower()
    if lowered in lower_map:
        return lower_map[lowered]

    slugged = "-".join(lowered.split())
    if slugged in lower_map:
        return lower_map[slugged]

    return safe_fallback


def _run_inference(
    artifacts: Dict[str, Any],
    statement: str,
    subject: Optional[str],
    speaker: Optional[str],
) -> tuple[str, str, str]:
    """Runs feature vectorization and LinearSVC prediction, returning (label, subject_used, speaker_used)."""
    import pandas as pd
    from scipy.sparse import hstack

    clean_statement = statement.strip() if isinstance(statement, str) else ""
    if not clean_statement:
        raise ValueError("Statement must be a non-empty string for ML prediction.")

    tfidf = artifacts["tfidf"]
    subject_encoder = artifacts["subject_encoder"]
    speaker_encoder = artifacts["speaker_encoder"]
    model = artifacts["model"]

    resolved_subject = _resolve_category(subject, subject_encoder, fallback="Other")
    resolved_speaker = _resolve_category(speaker, speaker_encoder, fallback="Other")

    text_features = tfidf.transform([clean_statement])
    subject_features = subject_encoder.transform(pd.DataFrame({"subject": [resolved_subject]}))
    speaker_features = speaker_encoder.transform(pd.DataFrame({"speaker": [resolved_speaker]}))

    final_features = hstack([text_features, subject_features, speaker_features])
    prediction = str(model.predict(final_features)[0])
    return prediction, resolved_subject, resolved_speaker


def predict_statement(
    statement: str,
    subject: Optional[str] = "Other",
    speaker: Optional[str] = "Other",
) -> str:
    """
    Predicts the LIAR class label for a statement with safe unknown subject/speaker handling.
    Preserved for backwards compatibility with existing ML unit tests.
    """
    artifacts = _load_artifacts()
    prediction, _, _ = _run_inference(artifacts, statement, subject, speaker)
    return prediction


def predict_claim_signal(
    statement: str,
    subject: Optional[str] = None,
    speaker: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Gracefully computes a supplementary ML prediction signal.
    Never raises exceptions; returns structured availability and error metadata on failure.
    """
    meta = _load_metadata(MODEL_DIR)
    model_name = str(meta.get("algorithm", "LinearSVC"))
    dataset = str(meta.get("dataset", "LIAR"))
    test_accuracy = round(float(meta.get("test_accuracy", 0.2644)), 4)

    try:
        artifacts = _load_artifacts()
        loaded_meta = artifacts.get("metadata", meta)
        model_name = str(loaded_meta.get("algorithm", model_name))
        dataset = str(loaded_meta.get("dataset", dataset))
        test_accuracy = round(float(loaded_meta.get("test_accuracy", test_accuracy)), 4)

        prediction, resolved_subject, resolved_speaker = _run_inference(
            artifacts, statement, subject, speaker
        )
        return {
            "available": True,
            "predicted_label": prediction,
            "subject_used": resolved_subject,
            "speaker_used": resolved_speaker,
            "model_name": model_name,
            "dataset": dataset,
            "test_accuracy": test_accuracy,
            "disclaimer": SUPPLEMENTARY_DISCLAIMER,
            "error": None,
        }
    except Exception as exc:
        logger.warning(f"Supplementary ML prediction skipped: {type(exc).__name__}: {exc}")
        return {
            "available": False,
            "predicted_label": None,
            "subject_used": "Other",
            "speaker_used": "Other",
            "model_name": model_name,
            "dataset": dataset,
            "test_accuracy": test_accuracy,
            "disclaimer": SUPPLEMENTARY_DISCLAIMER,
            "error": f"{type(exc).__name__}: {exc}",
        }


def get_ml_model_status() -> Dict[str, Any]:
    """
    Returns non-throwing ML model diagnostics for service status checks
    without forcing eager model deserialization if not yet loaded.
    """
    files_present = all((MODEL_DIR / fname).exists() for fname in REQUIRED_ARTIFACT_FILES)
    meta = _load_metadata(MODEL_DIR)
    return {
        "ml_model_files_present": files_present,
        "ml_model_loaded": _CACHED_ARTIFACTS is not None,
        "ml_model_name": str(meta.get("algorithm", "LinearSVC")),
        "ml_dataset": str(meta.get("dataset", "LIAR")),
        "ml_test_accuracy": round(float(meta.get("test_accuracy", 0.2644)), 4),
        "ml_load_error": _LOAD_ERROR,
    }
