# E-Commerce Order-to-Dispatch Lead-Time Prediction

![CI](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)

A leakage-aware machine-learning project investigating whether information available when an order is placed can predict whether warehouse dispatch will take more than five whole days.

**Target semantics are confirmed:** `shipping_date` in the supplied workbook is the warehouse dispatch date. This project predicts order-to-dispatch lead time, not customer delivery lateness.

> **Current result:** The 10,000-row dataset is clean, but checkout-time features show almost no predictive signal (expanded chronological holdout ROC-AUC approximately 0.484–0.510). No misleading model artifact is shipped. Prediction remains disabled until a model passes the evaluation gate.

## Target definition

The canonical target is:

```python
dispatch_over_5_days = (shipping_date - order_date).dt.days > 5
```

- `1`: more than five whole days from order placement to warehouse dispatch.
- `0`: five or fewer whole days from order placement to warehouse dispatch.

The five-day value is the dataset's analysis threshold, not a confirmed contractual SLA.

The workbook's `delivery_days` and `delivery_delayed` fields are legacy source names for the same order-to-dispatch duration and binary threshold. The training pipeline validates them for consistency but uses `dispatch_over_5_days` as its canonical target.

## Dataset audit

Source: `data/ecommerce_orders_processed.xlsx`

- 10,000 rows and 17 columns.
- No missing values or duplicate rows.
- 7,139 orders (71.39%) dispatched within five whole days.
- 2,861 orders (28.61%) took more than five whole days to dispatch.
- `shipping_date` is the warehouse dispatch date, confirmed by the project owner.

Dispatch date and elapsed duration are post-order outcomes. They are used only to construct the label and are excluded from model inputs.

## Feature policy

Only information plausibly available when an order is placed is used:
- Numeric: price, quantity, derived order value, order weekday and order month.
- Categorical: product category, customer segment, channel and device type.

Excluded: dispatch date, elapsed days, status, target, identifiers and address strings. Payment method is omitted from the production candidate feature set because it did not improve the audit results.

## Evaluation

A chronological 80/20 holdout compares a majority/prior baseline with Logistic Regression, Random Forest, Extra Trees, Gradient Boosting and HistGradientBoosting. None of the ML candidates achieved useful discrimination; ROC-AUC remained close to chance.

The majority baseline's 71.4% accuracy simply predicts that every order will dispatch within five days and misses every order taking longer. Accuracy alone is misleading. See [model evaluation](reports/model_evaluation.md) and [feature signal audit](reports/feature_signal_audit.md).

Reproduce the feature investigation:
```bash
python -m analysis.feature_signal_audit --data data/ecommerce_orders_processed.xlsx
```

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run training and evaluation

```bash
python -m pipelines.train --data data/ecommerce_orders_processed.xlsx --threshold-days 5
```

The script derives the dispatch target from order and dispatch dates, checks legacy source columns, excludes post-outcome fields, compares a majority baseline and five candidate classifiers, and reports ROC-AUC, average precision and Brier score. It will not save an artifact without `--external-validation-data` pointing to a genuinely later, independent labelled export. A candidate is saved only after it clears the internal chronological ROC-AUC gate and then passes a separate, later, independent validation export on ROC-AUC and average precision. The supplied workbook does not meet the internal gate, and no independent future dataset is currently available. Therefore no model artifact is saved.

## API and interface

```bash
uvicorn api.main:app --reload --port 8000
streamlit run app/streamlit_app.py
```

The API response uses `dispatch_over_5_days` and `dispatch_over_5_days_probability`. It estimates order-to-dispatch lead time only; it does not estimate customer arrival. Readiness and prediction return HTTP 503 until a validated model artifact exists.

## Tests and continuous integration

```bash
pytest -q
```

GitHub Actions runs unit tests, the dispatch-target training/evaluation path and the reproducible feature audit on pushes and pull requests.

## Operational event-data path

For a real order/warehouse export, validate and build an enriched modelling table:

```bash
python -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv
python -m analysis.build_dispatch_dataset --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv --threshold-days 5 --output data/operational_dispatch_model_table.csv --report reports/operational_dataset_build.json
```

The builder labels only orders with an authoritative dispatch event. Orders without a dispatch event are right-censored and excluded rather than being incorrectly labelled on-time. It joins the latest warehouse snapshot available at order placement and computes warehouse/carrier history only from earlier dispatch outcomes. For an independent future-period table, pass the earlier training period as `--history-orders` and `--history-events` so lagged history is available without leaking future outcomes. See the [data acquisition plan](DATA_ACQUISITION_PLAN.md), the ready-to-send [operational data export request](DATA_EXPORT_REQUEST.md), [data-owner outreach email template](DATA_OWNER_OUTREACH_TEMPLATE.md), [public dataset catalogue](DATASET_CATALOG.md) and [target definition](TARGET_DEFINITION.md).

## Separate public-data benchmark: LaDe-D

A separate Jilin last-mile courier-duration pilot is included as a research benchmark. It predicts courier acceptance-to-delivery duration, **not** the main order-to-warehouse-dispatch target. On its chronological 80/20 holdout, the Random Forest achieved 81.10-minute MAE versus 105.37 minutes for the training-median baseline (23.04% lower MAE). This one-city result is exploratory and does not validate the main project model.

- [Experiment methodology and reproducibility](experiments/lade_last_mile/README.md)
- [Measured pilot results and limitations](reports/LADE_D_JILIN_PILOT_RESULTS.md)
- [Successful experiment workflow and downloadable artifact](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/runs/48361345259)

## Project readiness

Track the seven workstreams and their remaining external dependencies in [PROJECT_READINESS.md](PROJECT_READINESS.md).

## Architecture

See [system architecture](docs/architecture.md) for the data, training, validation, API, UI and monitoring flow.

```mermaid
flowchart LR
  A[Orders + events + snapshots] --> B[Validation and leakage-safe features]
  B --> C[Time-based model experiments]
  C --> D[Independent future validation]
  D -->|Pass| E[Model artifact]
  D -->|Fail / missing| F[Prediction disabled]
  E --> G[FastAPI] --> H[Streamlit UI]
  G --> I[API metrics]
  G --> J[Outcome monitoring]
```

## Monitoring

For enriched warehouse/event features, train from the CSV tables created by the operational builder. Keep a separate, later export for the external validation set:

```bash
python -m pipelines.train_operational \
  --training-data data/operational_training_table.csv \
  --external-validation-data data/operational_future_table.csv \
  --output models/operational_dispatch_model.joblib \
  --report reports/operational_model_evaluation.json
```

This pipeline compares Logistic Regression, Random Forest, Extra Trees, Gradient Boosting and HistGradientBoosting against a prior-probability baseline. It reports ROC-AUC, average precision and Brier score and saves an artifact only if internal chronological validation and the strictly later external period both pass. The operational artifact is kept separate from the existing demo API artifact; API schema integration is deliberately not enabled until real data and model acceptance are available.

The API exposes aggregate request counts and latency at `/metrics`. When a pseudonymous `order_id` is provided, it also emits a privacy-minimized structured prediction event to application logs (order key, UTC prediction timestamp, probability and class only; no raw feature payload). Export and join these logs with authoritative dispatch outcomes as described in [monitoring documentation](monitoring/README.md). Once a validated model is genuinely serving predictions and actual dispatch outcomes are available, evaluate the delayed outcomes:

```bash
python -m analysis.monitor_dispatch_model --predictions monitoring/predictions.csv --threshold-days 5 --output reports/dispatch_monitoring.json
```

Use the blank schema in [monitoring/predictions_template.csv](monitoring/predictions_template.csv). Unobserved dispatch outcomes remain censored and are excluded from classification metrics. For feature distribution drift, run:

```bash
python -m analysis.monitor_feature_drift --reference data/reference_operational_table.csv --current data/current_operational_table.csv --output reports/feature_drift.json
```

PSI >= 0.2 is only a review flag; this script does not trigger automatic retraining.

## Deployment

A Render Blueprint is provided in [render.yaml](render.yaml). It deploys only the honest demo scaffold. Without a validated model artifact, the API health check can pass but `/ready` and `/predict` intentionally return HTTP 503. See [deployment guide](reports/DEPLOYMENT.md). No hosting account has been connected or deployed automatically.

## Screenshots

Only genuine screenshots should be added after running the UI/API. See [screenshot capture checklist](docs/screenshots/README.md).

## Operational data needed next

Start with the [operational data export request](DATA_EXPORT_REQUEST.md), which specifies the fields, timestamp rules, privacy constraints, export manifest and go/no-go checks for a source-system owner. A [data-owner outreach email template](DATA_OWNER_OUTREACH_TEMPLATE.md) is available to initiate a legitimate data-access conversation. Use the blank source-data templates in `data/templates/` and validate genuine exports before modelling:

```bash
python -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv
```

Collect order-time information such as warehouse, carrier/service level, inventory availability, destination region, package characteristics and dispatch cutoff. Tracking events must include an authoritative `dispatched` timestamp. Historical warehouse/carrier features must use only information available before each prediction timestamp. Templates contain schemas only; no sample outcomes have been fabricated.

## Separate public-data research experiment

A reproducible [LaDe-D Jilin last-mile ETA experiment](experiments/lade_last_mile/README.md) is provided as a separate benchmark. It predicts courier task duration from acceptance time and stop-area attributes; it does **not** validate the main warehouse-dispatch target. Download the small public split locally with `python -m scripts.download_lade_pilot` after installing `requirements-experiments.txt`. Raw external data and generated reports are git-ignored.

## Limitations

- Dataset provenance and representativeness are undocumented.
- Dispatch-duration counts are unusually regular; this may indicate a generated target but does not prove it.
- Checkout-time features currently perform at chance level.
- No independent future-period validation dataset is available; this is now a hard model-artifact gate.
- This is an evaluation and application scaffold, not a validated operational decision system.

## Author

**Ashwani Pandey** · [GitHub](https://github.com/Ashwani4545)
