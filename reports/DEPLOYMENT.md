# Deployment Guide

## Current deployment status

The application containers can be started, but **there is currently no validated model artifact**. The supplied workbook did not produce predictive signal above chance from the available order-time fields. Therefore, the API deliberately returns HTTP 503 from `/predict` until a validated model is available.

Do not describe this repository as a production-ready dispatch lead-time prediction service yet.

## Local setup

Python 3.11 is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Evaluate the supplied dataset

The workbook at `data/ecommerce_orders_processed.xlsx` is read by the training script:

```bash
python -m pipelines.train
```

This runs a chronological 80/20 holdout and compares the models with a majority-class baseline. A model artifact is saved only when the selected candidate meets the configured ROC-AUC and baseline-lift thresholds. With the current workbook, no model is saved.

## Run the API and UI

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

In a second terminal:

```bash
streamlit run app/streamlit_app.py
```

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Readiness: http://localhost:8000/ready
- Streamlit: http://localhost:8501

The health endpoint indicates whether the API process is running. Readiness requires a model artifact.

## Docker Compose

```bash
docker compose up --build
```

The API and Streamlit containers can start without a model. Prediction remains unavailable until a validated model is generated and included at `models/dispatch_over_5_days_model.joblib`.

## Tests

```bash
pytest -q
```

GitHub Actions runs the same test suite on pushes and pull requests to `main`.

## Before production

1. The project owner has confirmed that `shipping_date` represents warehouse dispatch. The five-day cutoff is a dataset analysis threshold, not a confirmed contractual SLA.
2. Collect pre-dispatch operational predictors such as fulfilment centre, carrier/service level, inventory availability, dispatch cutoff, warehouse backlog and destination region.
3. Build lagged historical carrier/route features using only information available before each order.
4. Validate on a later time period and an independent dataset.
5. Review precision, recall, calibration and operational cost at the chosen threshold.
6. Only then create and deploy a model artifact.
