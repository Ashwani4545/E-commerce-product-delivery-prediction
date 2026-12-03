# Monitoring workflow

## 1. API request metrics

The API exposes `GET /metrics` with in-process request counts and aggregate latency by route/status. Metrics reset when the process restarts; use a hosted metrics backend for durable production telemetry.

## 2. Prediction events

For predictions that must be joined to later dispatch outcomes, call the API at order placement and send a pseudonymous `order_id` in the request. The logged timestamp is the API prediction time; if inference is delayed after order placement, do not use that log as the order-to-dispatch clock start without adding the original order timestamp. The API emits a structured log event containing only:
- pseudonymous order key
- prediction timestamp (UTC)
- predicted probability
- predicted class

It does not log input features, addresses, names, email, or other personal data. Do not send a customer identifier as `order_id`. The hosting platform's log retention and access controls still apply.

Export these events and join the authoritative dispatch timestamp from the order/warehouse system. Populate `predictions_template.csv` with `order_id,prediction_at,probability,dispatched_at`. Leave `dispatched_at` blank while an order is still open; it is right-censored, not a negative example.

Run delayed-outcome evaluation:

```bash
python -m analysis.monitor_dispatch_model --predictions monitoring/predictions.csv --threshold-days 5 --output reports/dispatch_monitoring.json
```

The script reports ROC-AUC, average precision, Brier score, precision and recall only when enough labelled records and both classes are available.

## 3. Feature drift

Build reference and current operational feature tables with `analysis.build_dispatch_dataset`, then compare:

```bash
python -m analysis.monitor_feature_drift \
  --reference data/reference_operational_table.csv \
  --current data/current_operational_table.csv \
  --output reports/feature_drift.json
```

The script reports Population Stability Index (PSI) for the model features. PSI >= 0.2 is a review flag, not proof of model degradation. Investigate source data quality, seasonality, warehouse/carrier changes and business process changes before deciding whether to retrain.

## 4. Production limitations

- API request metrics are in-memory and reset on restart.
- Prediction events are emitted to standard application logs, not written to a durable database.
- The monitoring scripts are offline review tools; no automatic alerting or retraining is enabled.
- No validated model is currently available, so monitoring is a prepared workflow rather than evidence of production performance.
