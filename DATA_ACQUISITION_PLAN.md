# Operational data acquisition plan

The supplied workbook is suitable for a reproducible baseline investigation, but it does not contain enough operational information to predict dispatch lead time reliably. Do not manufacture or synthetically fill operational fields.

## Preferred source

Request an export from the actual order-management / warehouse-management / carrier tracking systems, not a manually reconstructed spreadsheet. Request a documented data dictionary and a named owner who can explain each event.

## Minimum extracts

1. **Orders:** pseudonymous order key, order-created timestamp with timezone, assigned warehouse, destination region/postal prefix, service level, carrier, inventory availability at order time, package weight/dimensions.
2. **Events:** order key, event type, event timestamp with timezone, source system, event code. At minimum include order accepted, picked, packed, dispatched, cancelled and returned where applicable.
3. **Snapshots:** timestamped warehouse backlog/capacity and carrier/route performance snapshots. Each snapshot must be timestamped so historical values can be reconstructed as they were known at prediction time.

Use the blank schemas in `data/templates/`. The event table must contain the authoritative `dispatched` event. The builder currently uses the earliest dispatch event per order. The business owner must confirm whether an order is considered dispatched on its first parcel dispatch or only after all split parcels have left the warehouse, and whether dispatch means carrier handover or another operational milestone.

## Privacy and quality

- Replace customer and order identifiers with stable pseudonymous keys before sharing.
- Do not export names, phone numbers, email addresses, full street addresses, payment credentials or free-text notes.
- Keep a separate, access-controlled key map at the source; it is not needed by this project.
- Preserve source timestamps and timezone offsets; do not convert dates to local midnight.
- Include cancellations, open orders and returns as events so censoring and eligibility can be analysed explicitly.
- Provide a data dictionary, export date, source system, date range, row counts and known exclusions.
- Share only data you are authorized to use. Apply the organization's retention and access policies.

## Validation workflow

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

The builder uses only completed dispatch events for labels and excludes orders without an observed dispatch timestamp as right-censored. It joins the latest warehouse snapshot available at or before order placement and creates entity-history rates only from dispatch outcomes strictly earlier than the order placement time.

## Acceptance before training

- Source owner confirms event semantics and target/SLA policy.
- No duplicate order keys and no invalid event chronology.
- Dispatch event coverage and excluded/censored order counts are reviewed.
- Feature timestamps prove every predictor existed at prediction time.
- Train/validation/test windows are time-separated.
- A genuinely later, independent labelled export is held out and not used for tuning.
