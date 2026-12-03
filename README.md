# E-Commerce Delivery Delay Prediction

A machine-learning application that estimates whether an e-commerce order will be delayed, using information available when the order is placed.

> **Project status:** The API and Streamlit application are being made reproducible. A trained model is not committed to this repository. Train a model from your own dataset before using the prediction endpoint.

## Problem
Late deliveries can lead to customer dissatisfaction, refunds, and service-level agreement (SLA) breaches. This project explores a classification approach for identifying orders at risk of delay before dispatch.

## Current functionality
- Reproducible training script using a CSV dataset.
- Scikit-learn preprocessing and Random Forest classification pipeline.
- FastAPI prediction API with input validation and health/readiness endpoints.
- Streamlit interface that calls the API.
- Pytest coverage for the API and training pipeline.
- Dockerfiles and Docker Compose configuration.

## Target definition
The training script derives the target from `shipping_date - order_date`:
- `delivery_delayed = 1` when delivery duration is greater than the configured SLA (default: 5 days).
- `delivery_delayed = 0` otherwise.

The shipping date is used only to create the historical training label; it is not a prediction feature.

## Dataset
The dataset is not included. Place your CSV at `data/ecommerce_orders_clean.csv` or pass another path using `--data`.

Required columns:

| Column | Description |
|---|---|
| `order_date` | Date the order was placed |
| `shipping_date` | Date the order was shipped/delivered, as represented by the source dataset |
| `price` | Unit price |
| `quantity` | Number of units |
| `category` | Product category |
| `customer_segment` | Segment known at order time |
| `channel` | Order channel |
| `device_type` | Device type |

Features: price, quantity, order value, order weekday, order month, category, customer segment, channel, and device type.

The old `customer_risk_score` feature has been removed from the proposed training workflow because it was calculated using target labels from the full dataset and could leak future outcome information.

## Setup
Python 3.10 or newer is recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

## Train
```bash
python -m pipelines.train --data data/ecommerce_orders_clean.csv
```

Optional arguments:
```bash
python -m pipelines.train --data path/to/orders.csv --output models/delivery_delay_model.joblib --sla-days 5
```

The script uses a stratified train/test split, fits preprocessing on training data, prints a classification report and confusion matrix, and saves the fitted pipeline to `models/delivery_delay_model.joblib`.

Do not report model performance until you have run this script on your actual dataset. Results depend on the dataset, target definition, and split.

## Run locally
Start the API:
```bash
uvicorn api.main:app --reload --port 8000
```
API documentation: [http://localhost:8000/docs](http://localhost:8000/docs).

Start Streamlit in a second terminal:
```bash
streamlit run app/streamlit_app.py
```
Open [http://localhost:8501](http://localhost:8501).

- `/health` checks whether the API process is running.
- `/ready` returns HTTP 503 until a trained model is loaded.
- `/predict` returns HTTP 503 if no trained model is available.

## Tests
```bash
pytest -q
```

## Docker
Train the model first, then build and start the services:
```bash
python -m pipelines.train --data data/ecommerce_orders_clean.csv
docker compose up --build
```
The API is exposed on port 8000 and Streamlit on port 8501.

## Repository structure
```text
api/                 FastAPI endpoints, request schema, model loader
app/                 Streamlit interface
pipelines/train.py   Reproducible training entry point
test/                API and training tests
data/                Add your dataset locally (not committed)
models/              Generated model artifact (not committed)
```

## Limitations and next steps
- Customer-history features are excluded until they can be generated from strictly past customer events and validated without temporal leakage.
- MLflow tracking, automated retraining, drift monitoring, weather inputs, and ETA regression are not part of the current runnable workflow.
- The model estimates a delay class/probability; it does not calculate an exact delivery date.
- Evaluate precision, recall, F1, class balance, and calibration on a time-based holdout before considering operational use.

## Author
**Ashwani Pandey** · [GitHub](https://github.com/Ashwani4545)
