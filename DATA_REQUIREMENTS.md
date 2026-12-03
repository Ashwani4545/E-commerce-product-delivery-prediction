# Data Requirements for a Credible Delivery-Risk Model

This document defines the data needed before this repository should become a business prediction service. Blank CSV schemas are provided in `data/templates/`; they are templates, not sample or synthetic observations.

## 1. Agree on the business question

The current workbook defines a provisional interval breach as more than five whole days between `order_date` and `shipping_date`. The source does not establish whether `shipping_date` means dispatch or customer receipt. The workbook also contains `Pending`, `Shipped`, and `Returned` statuses, so its rows cannot safely be treated as completed customer deliveries without source-owner confirmation.

For customer delivery promises, prefer:

- `order_placed_at`: when the order was accepted
- `promised_delivery_at`: customer-facing promised arrival timestamp captured at order placement
- `delivered_at`: actual proof-of-delivery timestamp

Define `is_late = delivered_at > promised_delivery_at`, with explicit policies for cancellations, returns, partial shipments, and orders not yet delivered.

If the intended use is dispatch-delay prediction, define a separate target based on `dispatched_at` and a documented dispatch SLA. Do not call dispatch delay customer delivery delay.

The training command now defaults to `--shipping-date-meaning unconfirmed` and will not save a model artifact until the meaning is explicitly confirmed. This flag records a source-owner decision; it does not independently verify the data.\n\n## 2. Record the prediction timestamp

Every training row must represent what was known at a specific decision point:

- Order-time model: `prediction_timestamp = order_placed_at`
- In-transit model: `prediction_timestamp` is the scheduled update time, such as a tracking event

Every feature must have been available at or before `prediction_timestamp`. Store event timestamps and feature snapshot timestamps so historical training data can be reconstructed without future information.

## 3. High-value operational fields

| Field | Why it may help | Availability rule |
|---|---|---|
| Fulfilment centre / warehouse | Processing capacity and location effects | Assigned by prediction time |
| Carrier and service level | Different networks and commitments | Selected by prediction time |
| Promised delivery window | Direct business commitment | Captured at order placement |
| Inventory availability / backorder flag | Stock shortages can delay fulfilment | Snapshot at prediction time |
| Warehouse backlog / queue size | Operational congestion | Snapshot at prediction time |
| Dispatch cutoff status | Orders after cutoff may wait for next cycle | Known at order placement |
| Destination region / postal prefix | Route distance and service coverage | Use region-level data; minimize precision |
| Package weight / dimensions | Handling and service eligibility | Known before dispatch |
| Weather / disruption indicators | Can affect routes and carriers | Use forecast available at prediction time, not later observed weather |
| Carrier/route historical performance | Recent service reliability | Aggregate only from events completed before prediction time |
| Warehouse/route historical performance | Repeated operational patterns | Strictly past-only aggregates |

Collect only fields with a clear operational meaning. Avoid names, phone numbers, emails, full street addresses, and raw personal identifiers as model features.

## 4. Recommended event-level schema

### Orders

- `order_id` (pseudonymous stable key)
- `order_placed_at`
- `promised_delivery_at`
- `destination_region`
- `warehouse_id`
- `carrier_id`
- `service_level`
- `package_weight`, `package_dimensions`
- `inventory_status_at_order`

### Fulfilment and tracking events

- `order_id`
- `event_type` (picked, packed, dispatched, in_transit, out_for_delivery, delivered, exception, returned)
- `event_at`
- `route_region`
- `carrier_event_code`

### Operational snapshots

- `snapshot_at`
- `warehouse_id`
- `backlog_count`
- `capacity_indicator`
- `carrier_route_id`
- `recent_completed_shipments`
- `recent_on_time_rate`, computed only from shipments completed before `snapshot_at`

## 5. Validate incoming files\n\nUse the templates in `data/templates/` as column contracts. Once real source-system exports are available, run:\n\n```bash\npython -m analysis.validate_operational_data --orders data/orders.csv --events data/tracking_events.csv --snapshots data/operational_snapshots.csv\n```\n\nThe validator checks required columns, unique order keys, explicit timezone offsets, event-to-order references, event chronology, and snapshot numeric ranges. It reports how many orders have a delivery event; it does not manufacture labels or decide how cancellations, returns, or partial shipments should be scored.\n\n## 6. Data quality and evaluation requirements

- Include delivered, late, cancelled, returned, and still-open orders with explicit status definitions.
- Do not label an open order on-time merely because its delivery date has not arrived; handle right-censoring separately.
- Retain timestamps and timezone rules, not only whole-day differences.
- Preserve the original promised date even if revised; record revisions as events.
- Track missingness and data lineage.
- Split by time, not random row shuffle. Use rolling-origin validation and a final untouched future period.
- Compare against operational baselines such as current carrier/route on-time rate.
- Evaluate ROC-AUC, PR-AUC, calibration, precision/recall at a business-approved threshold, false-alert volume, and the cost of missed late orders.
- Report performance by carrier, warehouse, service level, region, and time period where sample sizes permit.

## 7. Production acceptance gate

A model is not production-ready merely because a metric is above 0.5. Agree on a business baseline and minimum improvement before training. Require:

1. Confirmed target definition and prediction timestamp.
2. Documented, representative source data and data-quality checks.
3. Leakage-safe rolling validation and an untouched future test period.
4. Meaningful improvement over a business baseline with uncertainty estimates.
5. Calibration and threshold selection based on operational costs.
6. Privacy/security review, monitoring, alerting, rollback, and model ownership.

Until these conditions are met, keep the API prediction endpoint disabled.
