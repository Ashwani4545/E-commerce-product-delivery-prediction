import logging
import os

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.model import load_model
from api.schemas import PredictionInput, PredictionOutput

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def configured_cors_origins() -> list[str]:
    """Read explicitly allowed browser origins from the environment."""
    raw = os.getenv(
        "CORS_ALLOW_ORIGINS",
        "http://localhost:8501,http://127.0.0.1:8501",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="E-Commerce Delivery Delay Prediction API",
    description=(
        "Prediction service scaffold. Predictions are enabled only when a "
        "validated model artifact is available."
    ),
    version="1.2.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

model = None


@app.on_event("startup")
def startup_event():
    global model
    try:
        model = load_model()
        logger.info("Validated model loaded successfully.")
    except FileNotFoundError as exc:
        model = None
        logger.warning("%s", exc)


@app.get("/")
def root():
    return {
        "service": "ecommerce-delivery-delay-api",
        "status_endpoint": "/health",
        "readiness_endpoint": "/ready",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    """Liveness check: confirms that the API process is responding."""
    return {"status": "ok", "model_loaded": model is not None}


@app.get("/ready")
def readiness_check():
    """Readiness check: only ready to serve predictions with a loaded model."""
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="No validated model is available. See reports/model_evaluation.md.",
        )
    return {"status": "ready"}


@app.post("/predict", response_model=PredictionOutput)
def predict_delay(data: PredictionInput):
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="No validated model is available. See README.md for the evaluation workflow.",
        )

    features = data.dict()
    features["order_value"] = features["price"] * features["quantity"]
    input_df = pd.DataFrame([features])
    try:
        prediction = int(model.predict(input_df)[0])
        probability = float(model.predict_proba(input_df)[0][1])
    except Exception as exc:
        logger.exception("Prediction failed")
        raise HTTPException(
            status_code=500,
            detail="Prediction failed because the model and request features are incompatible.",
        ) from exc

    return {
        "delivery_delayed": prediction,
        "delay_probability": round(probability, 4),
        "prediction_label": "Delayed" if prediction == 1 else "On time",
    }
