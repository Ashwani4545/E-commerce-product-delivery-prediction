# Data Requirements for Order-to-Dispatch Lead-Time Prediction

This document defines the source data needed before this repository can become a useful dispatch-risk prediction service. Blank CSV schemas in `data/templates/` are templates, not sample observations.

## 1. Confirmed business question and target

The project owner confirmed that `shipping_date` is the warehouse dispatch date. The target is `dispatch_over_5_days = 1` when `(shipping_date - order_date).days > 5`. This measures order-to-dispatch lead time, not customer delivery lateness. The five-day cutoff is an analysis threshold inherited from the workbook, not a confirmed contractual SLA. The current repository target contract is fixed at five days; changing it requires a coordinated update to the target name, training pipeline and API. The current repository target contract is fixed at five days; changing it requires a coordinated update to the target name, training pipeline and API.

The workbook's `delivery_days` and `delivery_delayed` fields are legacy names for this same dispatch interval. The training pipeline checks them for consistency but does not use them as model inputs.

## 2. Prediction timestamp

For the current order-time use case, `prediction_timestamp = order_placed_at`. Every feature must have been available at or before order placement. Store source timestamps and snapshot timestamps so historical features can be reconstructed without future information.

A future in-transit model would be a separate use case with a separate prediction timestamp and target; do not mix it with this order-time model.

## 3. Useful operational fields

| Field | Why it may help | Availability rule |
|---|---|---|
| Warehouse / fulfilment centre | Processing capacity and location effects | Assigned by order placement |
| Carrier and service level | Network and handling differences | Selected by prediction time |
| Inventory availability / backorder | Stock shortages can delay fulfilment | Snapshot at prediction time |
| Warehouse backlog / queue size | Operational congestion | Snapshot at prediction time |
| Dispatch cutoff status | Orders after cutoff may wait for next cycle | Known at order placement |
| Destination region | Regional processing and carrier coverage | Region-level only; avoid full addresses |
| Package weight / dimensions | Handling and service eligibility | Known before dispatch |
| Historical warehouse dispatch performance | Repeated operational patterns | Aggregate only from earlier dispatches |
| Historical carrier/route dispatch performance | Recent network reliability | Use events completed before prediction time |

Collect only fields with clear operational meaning. Avoid names, phone numbers, emails, full street addresses and raw personal identifiers as model features.

## 4. Recommended source schema

### Orders
- `order_id` (pseudonymous stable key)
- `order_placed_at`
- `destination_region`
- `warehouse_id`
- `carrier_id`
- `service_level`
- `inventory_status_at_order`
- package weight and dimensions

### Fulfilment events
- `order_id`
- `event_type` (picked, packed, dispatched, exception, cancelled, returned)
- `event_at`
- `route_region`
- `carrier_event_code`

The authoritative `dispatched` event timestamp is the outcome timestamp used to construct the dispatch label. Do not use it or any later event as a predictor for an order-time model.

### Operational snapshots
- `snapshot_at`
- `warehouse_id`
- `backlog_count`
- `capacity_indicator`
- `carrier_route_id`
- `recent_dispatched_orders`
- `recent_over_5_day_dispatch_rate`, computed only from dispatch outcomes known before `snapshot_at`

## 5. Validate incoming files

Use the templates in `data/templates/` and run:

```bash
python -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv
```

The validator checks schema, unique order IDs, explicit timezone offsets, event-to-order references, event chronology and snapshot numeric ranges. It reports orders with an authoritative dispatch event; it does not fabricate missing outcomes.

Build an enriched modelling table with leakage-safe lagged warehouse/carrier features:

```bash
python -m analysis.build_dispatch_dataset --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv --threshold-days 5 --output data/operational_dispatch_model_table.csv --report reports/operational_dataset_build.json
```

The builder excludes orders without an observed dispatch event as right-censored, joins only the latest warehouse snapshot at or before order placement, and computes entity history from outcomes strictly earlier than the current order.

## 6. Data quality and evaluation requirements

- Only orders with a valid dispatched event have a fully observed order-to-dispatch duration.
- Do not label an order still awaiting dispatch as within five days simply because the threshold has not yet elapsed; handle right-censoring and open orders separately.
- Define policies for cancelled, returned, split and partially dispatched orders.
- Retain timestamps and timezone rules, not only whole-day differences.
- Split by time, not random row shuffle. Use rolling-origin validation and a final untouched future period.
- Compare against an operational baseline, such as current warehouse dispatch performance.
- Evaluate ROC-AUC, PR-AUC, calibration, precision/recall at an operational threshold, false-alert volume and the cost of missed long-dispatch orders.
- Report performance by carrier, warehouse, service level, region and time period where sample sizes permit.

## 7. Production acceptance gate

A model is not production-ready merely because a metric is above 0.5. Require:

1. Confirmed target definition and prediction timestamp.
2. Documented, representative source data and data-quality checks.
3. Leakage-safe rolling validation and an untouched future test period.
4. Meaningful improvement over an operational baseline with uncertainty estimates.
5. Calibration and threshold selection based on operational costs.
6. Privacy/security review, monitoring, alerting, rollback and model ownership.

Until these conditions are met, keep the API prediction endpoint disabled.
