# Operational data export request

**Purpose:** obtain the minimum authorized OMS/WMS/carrier data needed to evaluate order-to-warehouse-dispatch lead-time prediction using real operational evidence.

This request is for a data owner or analyst who can export records from the source systems. The repository's CSV files under `data/templates/` are **headers only**; do not populate them with invented or illustrative observations.

## 1. Business question and prediction point

For each eligible order, the intended prediction point is **when the order is placed** (`order_placed_at`). The outcome is the elapsed time until the business-defined warehouse dispatch event.

The current analytical label is:

```python
dispatch_over_5_days = (dispatch_timestamp - order_placed_at).days > 5
```

The five-day threshold is inherited from the supplied workbook. It is **not** represented as an approved contractual SLA. Before export sign-off, the business owner must confirm:
- whether the clock uses calendar days or business days;
- which source event starts the clock;
- whether dispatch means first parcel leaving or all parcels leaving;
- whether the dispatch milestone is carrier handover, manifest closure, or another event;
- how cancelled, returned, split, partially dispatched and reopened orders are treated.

Do not change the repository target or label policy based on an undocumented assumption.

## 2. Requested extracts

Export the following three CSVs. Use the exact column names in the templates so the validation and feature-building commands can read them.

### A. Orders — one row per order

Template: [data/templates/orders_template.csv](data/templates/orders_template.csv)

| Column | Meaning / export rule |
|---|---|
| `order_id` | Stable pseudonymous key shared by all three extracts. |
| `order_placed_at` | Order creation/acceptance timestamp with UTC offset. |
| `destination_region` | Coarse region or postal prefix only; no street address. |
| `warehouse_id` | Fulfilment warehouse assigned at prediction time. |
| `carrier_id` | Carrier selected/known at prediction time; blank if not yet assigned. |
| `service_level` | Service tier known at prediction time. |
| `inventory_status_at_order` | Stock availability/backorder state as known at order time. |
| `package_weight_kg` | Weight known at prediction time; blank if unavailable then. |
| `package_length_cm`, `package_width_cm`, `package_height_cm` | Dimensions known at prediction time; blank if unavailable then. |

Do not backfill an order-time field using a later value. If a field was assigned after order placement, leave it unavailable for this order-time dataset.

### B. Fulfilment / tracking events — multiple rows per order

Template: [data/templates/tracking_events_template.csv](data/templates/tracking_events_template.csv)

| Column | Meaning / export rule |
|---|---|
| `order_id` | Same pseudonymous key as the orders extract. |
| `event_type` | Stable event name/code mapped to a documented event dictionary. Include accepted, picked, packed, dispatched, cancelled, returned and relevant exception events where available. |
| `event_at` | Event occurrence timestamp with UTC offset, not the time the export was generated. |
| `route_region` | Coarse route/region where relevant; no precise GPS or street-level location. |
| `carrier_event_code` | Source event code where available. |

Include the authoritative dispatch event and its timestamp. Also include orders that have **not yet dispatched** and their available events; these are needed to identify right-censored/open orders rather than falsely labelling them as on-time. Provide the event-code dictionary and explain duplicate, corrected and out-of-order events.

### C. Operational snapshots — multiple rows over time

Template: [data/templates/operational_snapshots_template.csv](data/templates/operational_snapshots_template.csv)

| Column | Meaning / export rule |
|---|---|
| `snapshot_at` | Exact time the snapshot represents, with UTC offset. |
| `warehouse_id` | Warehouse represented by the snapshot. |
| `backlog_count` | Open workload count at that time. |
| `capacity_indicator` | Documented capacity measure; include units/meaning in the data dictionary. |
| `carrier_route_id` | Route/network grouping if available. |
| `recent_dispatched_orders` | Count over a documented lookback window. |
| `recent_over_5_day_dispatch_rate` | Historical rate calculated only from outcomes already known at snapshot time; otherwise leave blank. |

Prefer the finest reliable historical cadence available (for example, hourly or daily). Do not generate historical snapshots from current values. If the source cannot provide a field historically, omit its value rather than reconstructing it with future information.

## 3. Date range and validation split

- Prefer at least **6–12 months** of history if available, covering normal and peak periods.
- Include all order states, not only completed or successful orders.
- Preserve enough recent history to reserve a genuinely later period for independent validation.
- Agree the date boundaries with the project owner before export. Do not randomly split rows to create a future holdout.
- Keep the source export date and the covered event/order date range in the delivery notes.

The amount of data required depends on event coverage, operational variation and label prevalence. A large row count alone does not guarantee a useful dataset.

## 4. Privacy, security and governance

- Replace direct customer/order identifiers with stable pseudonymous keys before transfer.
- Do **not** export names, phone numbers, email addresses, full street addresses, payment credentials, free-text customer notes or precise GPS traces.
- Keep any re-identification key separately inside the source organization; this project does not need it.
- Transfer only through an organization-approved secure channel. Do not commit raw operational data to a public Git repository.
- Confirm that the organization is authorized to share the data for this evaluation and specify retention/deletion requirements.
- Restrict access to the smallest necessary group.

## 5. Include a short export manifest

Alongside the CSVs, provide a data dictionary and a short manifest containing:
- source system and table/report names;
- named data owner and technical contact;
- export generation timestamp and timezone;
- covered order/event/snapshot date ranges;
- row counts for each file;
- event-code mapping and dispatch-event definition;
- timezone and daylight-saving handling;
- known exclusions, missingness and data-quality caveats;
- split-shipment, cancellation, return and partial-dispatch policy;
- confirmation of authorization and approved transfer method.

## 6. Validation and build commands

After placing approved extracts in the local project data directory, run:

```bash
python -m analysis.validate_operational_data \
  --orders data/orders.csv \
  --events data/tracking_events.csv \
  --snapshots data/operational_snapshots.csv \
  --output reports/operational_data_validation.json

python -m analysis.build_dispatch_dataset \
  --orders data/orders.csv \
  --events data/tracking_events.csv \
  --snapshots data/operational_snapshots.csv \
  --threshold-days 5 \
  --output data/operational_dispatch_model_table.csv \
  --report reports/operational_dataset_build.json
```

Review validation errors, dispatch-event coverage, excluded/open-order counts, duplicate/corrected events and feature availability before training. Orders without an observed dispatch outcome must remain censored/excluded from completed-outcome classification labels.

## 7. Go / no-go checklist

Do not start model training until the data owner and project owner can answer **yes** to all applicable items:

- [ ] The export is genuine, authorized and traceable to named source systems.
- [ ] Order keys join consistently across orders and events.
- [ ] Timestamp timezone and event semantics are documented.
- [ ] The authoritative dispatch milestone and split-shipment rule are approved.
- [ ] Open, cancelled, returned and partial orders are represented and handled explicitly.
- [ ] Every predictor is available at or before the order-time prediction point.
- [ ] Historical snapshots are genuinely historical, not reconstructed from current state.
- [ ] A later, untouched period can be reserved for independent validation.
- [ ] Privacy and secure-transfer requirements have been met.

**Current blocker:** no genuine OMS/WMS/carrier export has been supplied. Until that changes, the main warehouse-dispatch model remains an evaluation scaffold and prediction stays disabled.
