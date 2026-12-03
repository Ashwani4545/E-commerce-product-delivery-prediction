import logging
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.model import load_model
from api.schemas import PredictionInput

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="E-Commerce Delivery Delay Prediction API",
    description="Predicts delivery-delay risk for an order before dispatch.",
    version="1.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

model = None

@app.on_event("startup")
def startup_event():
    global model
    try:
        model = load_model()
        logger.info("Trained model loaded successfully.")
    except FileNotFoundError as exc:
        model = None
        logger.warning("%s", exc)

@app.get("/")
def root():
    return {"message": "E-Commerce Delivery Delay Prediction API", "docs": "/docs"}

@app.get("/health")
def health_check():
    return {"status": "ok", "model_loaded": model is not None}

@app.get("/ready")
def readiness_check():
    if model is None:
        raise HTTPException(status_code=503, detail="Model is unavailable. Train the model first.")
    return {"status": "ready"}

@app.post("/predict")
def predict_delay(data: PredictionInput):
    if model is None:
        raise HTTPException(status_code=503, detail="Model is unavailable. Train it using the README instructions.")
    features = data.dict()
    features["order_value"] = features["price"] * features["quantity"]
    input_df = pd.DataFrame([features])
    try:
        prediction = int(model.predict(input_df)[0])
        probability = float(model.predict_proba(input_df)[0][1])
    except Exception as exc:
        logger.exception("Prediction failed")
        raise HTTPException(status_code=500, detail="Prediction failed. Check model and feature compatibility.") from exc
    return {
        "delivery_delayed": prediction,
        "delay_probability": round(probability, 4),
        "prediction_label": "Delayed" if prediction == 1 else "On time",
    }
