# E-Commerce Order-to-Dispatch Lead-Time Prediction

![CI](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)

A leakage-aware machine-learning project investigating whether information available when an order is placed can predict whether warehouse dispatch will take more than five whole days.

**Target semantics are confirmed:** `shipping_date` in the supplied workbook is the warehouse dispatch date. This project predicts order-to-dispatch lead time, not customer delivery lateness.

> **Current result:** The 10,000-row dataset is clean, but checkout-time features show almost no predictive signal (chronological holdout ROC-AUC approximately 0.49–0.51). No misleading model artifact is shipped. Prediction remains disabled until a model passes the evaluation gate.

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

A chronological 80/20 holdout compares a majority baseline, Logistic Regression, Random Forest and Extra Trees. None of the ML candidates achieved useful discrimination; ROC-AUC remained close to chance.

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

The script derives the dispatch target from order and dispatch dates, checks legacy source columns, excludes post-outcome fields, and writes `reports/model_evaluation.json`. A model is saved only if it achieves ROC-AUC >= 0.55 and improves on the majority baseline by more than 0.02. The current dataset does not meet that gate.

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

GitHub Actions runs the test suite and reproducible feature audit on pushes and pull requests.

## Operational data needed next

Use the blank source-data templates in `data/templates/` and validate genuine exports before modelling:

```bash
python -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv
```

Collect order-time information such as warehouse, carrier/service level, inventory availability, destination region, package characteristics and dispatch cutoff. Tracking events must include an authoritative `dispatched` timestamp. Historical warehouse/carrier features must use only information available before each prediction timestamp. Templates contain schemas only; no sample outcomes have been fabricated.

## Limitations

- Dataset provenance and representativeness are undocumented.
- Dispatch-duration counts are unusually regular; this may indicate a generated target but does not prove it.
- Checkout-time features currently perform at chance level.
- No independent external validation dataset is available.
- This is an evaluation and application scaffold, not a validated operational decision system.

## Author

**Ashwani Pandey** · [GitHub](https://github.com/Ashwani4545)
