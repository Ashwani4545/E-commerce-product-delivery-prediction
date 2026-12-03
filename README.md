# E-Commerce Delivery Delay Prediction

![CI](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/workflows/ci.yml/badge.svg)

A leakage-aware machine-learning project that investigates whether order details available at checkout can predict a delivery delay.

> **Current result:** The supplied 10,000-row dataset is clean, but the tested checkout-time features do not show predictive signal (chronological holdout ROC-AUC is approximately 0.49–0.51). The training pipeline therefore refuses to save a misleading model. The API and Streamlit interface are available, but prediction remains disabled until a better dataset or informative pre-dispatch features are available.

## Problem and target

The target is defined as an order taking **more than 5 whole days** from `order_date` to `shipping_date`:

- `delivery_delayed = 1`: elapsed days > 5
- `delivery_delayed = 0`: elapsed days <= 5

The supplied workbook's `delivery_days` and `delivery_delayed` columns agree exactly with this definition. `shipping_date` is used only to construct the historical label and is never passed to the model. **Confirm the business meaning of `shipping_date`:** if it is the dispatch date rather than the customer's receipt date, this target measures order-to-dispatch delay, not end-to-end delivery delay.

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

**Interpretation:** 71.4% accuracy from the majority baseline is not evidence of a useful predictor; it simply predicts every order as on-time and misses every delayed order. The supplied dataset does not support a credible checkout-time delay prediction claim.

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
python -m pipelines.train --data path/to/orders.xlsx --sla-days 5
```

The script validates the target against the SLA definition, excludes post-outcome fields, compares models against a baseline, and writes an evaluation report. It saves `models/delivery_delay_model.joblib` **only if** a candidate achieves ROC-AUC >= 0.55 and beats the baseline by more than 0.02. Otherwise it removes any stale model artifact and reports that no deployable model was found.

## API and interface

Start the API:

```bash
uvicorn api.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

Start Streamlit in a second terminal:

```bash
streamlit run app/streamlit_app.py
```

Open http://localhost:8501. `/health` reports process status; `/ready` and `/predict` return HTTP 503 until a validated model artifact exists. This is intentional: the application must not pretend that a weak model is production-ready.

## Tests and continuous integration

```bash
pytest -q
```

GitHub Actions runs the test suite on pushes and pull requests to `main`.

## Docker

The containers can be built without a trained model; the API remains healthy but returns HTTP 503 for prediction until a validated model artifact exists. Train/evaluate first. If a model is produced, then run:

```bash
docker compose up --build
```

With the current dataset, no model is expected, so the API readiness check will remain unhealthy until a stronger dataset supports a model.

## What would make this project genuinely predictive?

Collect operational data that is known before dispatch and has a plausible relationship with delay, such as warehouse/fulfilment location, carrier, promised delivery window, inventory availability, warehouse backlog, destination region, carrier service level, dispatch cutoff, and historical carrier/route performance computed strictly from earlier records. Use a chronological holdout and evaluate calibration, precision/recall at an operational threshold, and performance across time and segments.

## Limitations

- The dataset appears highly regular and may be synthetic; its origin and collection process are undocumented. The meaning of `shipping_date` also needs confirmation.
- No independent external validation dataset is available.
- The current model candidates perform at chance level, so no trained artifact is shipped.
- This project is an evaluation and application scaffold, not a validated logistics decision system.

## Author

**Ashwani Pandey** · [GitHub](https://github.com/Ashwani4545)
