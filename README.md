# E-Commerce Delivery Delay Prediction

![CI](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)

A leakage-aware machine-learning project investigating whether order-time information can predict a logistics SLA breach. The supplied workbook's `shipping_date` meaning is not documented, so its current target is treated as a provisional order-to-shipping interval.

> **Current result:** The supplied 10,000-row dataset is clean, but the tested checkout-time features do not show predictive signal (chronological holdout ROC-AUC is approximately 0.49–0.51). The training pipeline therefore refuses to save a misleading model. The API and Streamlit interface are available as an integration demo, but prediction remains disabled until a better dataset or informative pre-dispatch features are available.

## Project status and documentation

- **Model status:** research/evaluation only; no validated model artifact is shipped.
- **Evaluation:** [Model evaluation report](reports/model_evaluation.md)
- **Feature investigation:** [Feature signal audit](reports/feature_signal_audit.md)
- **Next data collection:** [Data requirements](DATA_REQUIREMENTS.md)
- **Model scope and limitations:** [Model card](MODEL_CARD.md)
- **Deployment and security notes:** [Security policy](SECURITY.md)
- **Contribution guide:** [CONTRIBUTING.md](CONTRIBUTING.md)

## Problem and target

The current workbook supports only a **provisional order-to-shipping interval target**: more than 5 whole days from `order_date` to `shipping_date`. It is not yet verified as customer delivery lateness.

- `delivery_delayed = 1`: elapsed days > 5
- `delivery_delayed = 0`: elapsed days <= 5

The supplied workbook's `delivery_days` and `delivery_delayed` columns agree exactly with this arithmetic definition. `shipping_date` is used only to construct the historical label and is never passed to the model. Its business meaning is unconfirmed. The presence of `Pending`, `Shipped`, and `Returned` statuses also means these rows must not automatically be treated as completed customer deliveries.

## Dataset audit

Source file: `data/ecommerce_orders_processed.xlsx`

- 10,000 rows and 17 columns
- No missing values or duplicate rows in the supplied workbook
- 7,139 on-time examples (71.39%) and 2,861 delayed examples (28.61%)
- `delivery_days` is exactly the whole-day difference between `shipping_date` and `order_date`
- `delivery_delayed` is exactly `delivery_days > 5`

The target is therefore trivially recoverable from post-order shipping information. Those post-outcome fields must not be model inputs. IDs and address strings are also excluded.

## Feature policy

Only information plausibly available when an order is placed is used:

- Numeric: `price`, `quantity`, derived `order_value`, order weekday and order month
- Categorical: `category`, `customer_segment`, `channel`, `device_type`

Excluded: `shipping_date`, `delivery_days`, `delivery_status`, `delivery_delayed`, order/customer/product IDs, and shipping/billing addresses. `payment_method` is currently omitted from the feature set pending evidence that it contributes useful signal.

## Evaluation result

A chronological 80/20 holdout (earlier orders for training, latest orders for testing) was used to compare a majority-class baseline, Logistic Regression, Random Forest and Extra Trees. None of the ML candidates achieved ROC-AUC above 0.50 or showed useful lift over chance. Full metrics and confusion matrices are in [`reports/model_evaluation.md`](reports/model_evaluation.md) and [`reports/model_evaluation.json`](reports/model_evaluation.json).

**Interpretation:** 71.4% accuracy from the majority baseline is not evidence of a useful predictor; it simply predicts every order as on-time and misses every delayed order. The supplied dataset does not support a credible checkout-time delay prediction claim. The extended [feature signal audit](reports/feature_signal_audit.md) also tests payment method, raw IDs, strictly prior-only customer/product history, and five expanding time windows.

Reproduce the extended investigation with:

```bash
python -m analysis.feature_signal_audit --data data/ecommerce_orders_processed.xlsx
```

## Setup

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run the evaluation

The included workbook is supported directly:

```bash
python -m pipelines.train
```

Or supply another CSV/XLSX file:

```bash
python -m pipelines.train --data path/to/orders.xlsx --sla-days 5 --shipping-date-meaning unconfirmed
```

The script validates the arithmetic target, excludes post-outcome fields, compares models against a baseline, and writes an evaluation report. By default, `--shipping-date-meaning unconfirmed` prevents model artifact creation even if a metric gate is met. Only set `dispatch` or `delivery` after the source-data owner confirms what `shipping_date` represents. A model is still saved only if it achieves ROC-AUC >= 0.55 and beats the baseline by more than 0.02.

## API and interface

Start the API:

```bash
uvicorn api.main:app --reload --port 8000
```

- Interactive API documentation: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Readiness: http://localhost:8000/ready

Start Streamlit in a second terminal:

```bash
streamlit run app/streamlit_app.py
```

Open http://localhost:8501. The interface demonstrates API integration; it does not simulate predictions when a model is absent. `/health` reports process status, while `/ready` and `/predict` return HTTP 503 until a validated model artifact exists. This is intentional.

For local configuration, copy `.env.example` to `.env` and set only non-secret values. Configure `CORS_ALLOW_ORIGINS` to exact trusted browser origins when deploying.

## Tests and continuous integration

```bash
pytest -q
```

GitHub Actions runs the test suite on pushes and pull requests to `main`. Tests cover dataset validation, leakage exclusions, API health/readiness, request validation, and the prediction response contract using a stub model.

## Docker

The containers can be built without a trained model; the API remains live but is not ready to serve predictions. Train/evaluate first. If a model is produced, then run:

```bash
docker compose up --build
```

With the current dataset, no model is expected, so the API readiness check will remain unavailable until a stronger dataset supports a model.

## What would make this project genuinely predictive?

Use the new source-data templates in `data/templates/` and validate owner-supplied files before model work:\n\n```bash\npython -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv\n```\n\nCollect real operational data known at the prediction timestamp, including promised delivery time, warehouse/carrier/service level, inventory status, tracking events, and timestamped backlog snapshots. The templates are schemas only; they contain no fabricated examples or outcomes. Use a chronological holdout and evaluate calibration, precision/recall at an operational threshold, and performance across time and segments.

## Limitations

- The dataset appears highly regular and may be synthetic; its origin and collection process are undocumented. The meaning of `shipping_date` is unconfirmed, and several status values do not represent completed deliveries.
- No independent external validation dataset is available.
- The current model candidates perform at chance level, so no trained artifact is shipped.
- A single chronological holdout is preliminary evidence, not proof of generalization.
- This project is an evaluation and application scaffold, not a validated logistics decision system.

## Author

**Ashwani Pandey** · [GitHub](https://github.com/Ashwani4545)
