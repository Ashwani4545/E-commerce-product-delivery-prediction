"""Model loading utilities. Importing this module has no filesystem side effects."""
import os
from pathlib import Path

import joblib

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "dispatch_over_5_days_model.joblib"


def get_model_path() -> Path:
    configured = os.getenv("MODEL_PATH")
    return Path(configured).expanduser() if configured else DEFAULT_MODEL_PATH


def load_model():
    model_path = get_model_path()
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Validated model not found at '{model_path}'. "
            "Run: python -m pipelines.train --data data/ecommerce_orders_processed.xlsx. "
            "The supplied dataset may not produce a deployable model; see reports/model_evaluation.md."
        )
    return joblib.load(model_path)
