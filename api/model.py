"""Model loading utilities. Importing this module has no filesystem side effects."""
import os
from pathlib import Path
import joblib

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "delivery_delay_model.joblib"

def get_model_path() -> Path:
    configured = os.getenv("MODEL_PATH")
    return Path(configured).expanduser() if configured else DEFAULT_MODEL_PATH

def load_model():
    model_path = get_model_path()
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Trained model not found at '{model_path}'. "
            "Train it first with: python -m pipelines.train --data data/ecommerce_orders_clean.csv"
        )
    return joblib.load(model_path)
