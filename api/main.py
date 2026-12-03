import json
import logging
import os
from datetime import datetime, timezone
from time import perf_counter

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.monitoring import request_metrics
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
    title="E-Commerce Dispatch Lead-Time Risk API",
    description=(
        "Predicts whether order-to-dispatch lead time will exceed five whole days. "
        "This is not a customer delivery ETA; inference requires a validated model artifact."
    ),
    version="1.3.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

model = None


@app.middleware("http")
async def collect_request_metrics(request, call_next):
    started = perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        request_metrics.observe(request.url.path, status_code, perf_counter() - started)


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
        "service": "ecommerce-dispatch-lead-time-api",
        "status_endpoint": "/health",
        "readiness_endpoint": "/ready",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    """Liveness check: confirms that the API process is responding."""
    return {"status": "ok", "model_loaded": model is not None}


@app.get("/metrics")
def metrics_endpoint():
    """Expose aggregate in-process request counts and latency; no payload data."""
    return {"requests": request_metrics.snapshot()}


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
def predict_dispatch_lead_time(data: PredictionInput):
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="No validated model is available. See README.md for the evaluation workflow.",
        )

    features = data.dict(exclude={"order_id"})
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

    if data.order_id:
        prediction_event = {
            "event": "dispatch_prediction",
            "order_id": data.order_id,
            "prediction_at": datetime.now(timezone.utc).isoformat(),
            "probability": round(probability, 6),
            "predicted_class": prediction,
        }
        # Deliberately log only the pseudonymous join key and prediction metadata.
        # Raw request features and personal data are never written to logs.
        logger.info("prediction_event=%s", json.dumps(prediction_event, separators=(",", ":")))

    return {
        "dispatch_over_5_days": prediction,
        "dispatch_over_5_days_probability": round(probability, 4),
        "prediction_label": "Over 5 days to dispatch" if prediction == 1 else "Within 5 days to dispatch",
    }
