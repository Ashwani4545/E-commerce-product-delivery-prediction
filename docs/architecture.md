# System architecture

The current workbook path is a reproducible baseline/evaluation path. The operational-event path is the intended next data path. Both share the same order-to-dispatch target semantics; neither path should generate predictions until the candidate passes independent future-period validation.

```mermaid
flowchart TD
    A[Order-management export] --> B[Schema and chronology validation]
    C[Warehouse and carrier event export] --> B
    D[Timestamped operational snapshots] --> B
    B --> E[Dispatch label and leakage-safe feature builder]
    E --> F[Time-ordered training and candidate comparison]
    F --> G[Independent future-period validation]
    G -->|Passes all gates| H[Versioned model artifact]
    G -->|Fails or unavailable| I[Prediction remains disabled]
    H --> J[FastAPI prediction service]
    J --> K[Streamlit demonstration UI]
    J --> L[Aggregate request metrics]
    J --> M[Prediction/outcome monitoring]
    M --> N[Drift and performance review]
```

## Current safeguards

- `shipping_date` is treated as the warehouse dispatch timestamp in the original workbook.
- Dispatch dates and elapsed duration are excluded from order-time predictors.
- Operational labels are created only from authoritative dispatched events.
- Open orders without a dispatch event are treated as censored, not as on-time.
- Warehouse snapshots are joined backward in time; future snapshots are not valid predictors.
- Entity history uses outcomes strictly earlier than the current order timestamp.
- A model artifact requires both internal chronological signal and a separate, later validation period.
- API request metrics do not retain request payloads or customer identifiers.

## Runtime status

The API and Streamlit UI are application scaffolding. A healthy API process does not imply that a model is ready. `/health` is liveness; `/ready` is model readiness. With no validated model artifact, `/ready` and `/predict` intentionally return HTTP 503.
