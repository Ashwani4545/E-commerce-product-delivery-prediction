# Deployment and project readiness report

## Verified status

**Application scaffold: implemented. Predictive model: not validated. Live deployment: not verified.**

The repository contains a FastAPI API, Streamlit UI, Dockerfiles, Docker Compose configuration, a Render Blueprint, tests and GitHub Actions CI. These files make the application reproducible; they do not prove that a hosted service is live.

The API deliberately separates liveness from prediction readiness:
- `/health` reports whether the API process responds.
- `/ready` returns HTTP 503 until a validated model artifact is loaded.
- `/predict` returns HTTP 503 until a validated model artifact is loaded.

No validated model artifact is committed or approved. Do not bypass this gate by placing an unvalidated model file in the model directory.

## Model evidence

The supplied workbook contains 10,000 records. The confirmed target is order-to-warehouse-dispatch duration, with `shipping_date` representing dispatch. The current five-day cutoff is an analytical threshold, not an approved contractual SLA.

On the chronological 80/20 holdout, five candidate classifiers achieved ROC-AUC between 0.4839 and 0.5102. The test positive rate was 27.9%; the majority baseline achieved 72.1% accuracy but zero recall for orders taking more than five days to dispatch. These results do not support a useful predictor.

See [model evaluation](model_evaluation.md), [feature signal audit](feature_signal_audit.md) and the [model card](../MODEL_CARD.md) for details and caveats.

## What is required before a real predictor can be deployed

1. Obtain genuine, authorized OMS/WMS/carrier order, event and historical snapshot data.
2. Confirm dispatch-event semantics, the business clock and split/cancel/return policies with a data/business owner.
3. Validate data quality and build leakage-safe order-time features.
4. Pass chronological evaluation and a genuinely later independent validation period.
5. Confirm calibration, operational thresholds, segment performance and business costs.
6. Integrate the accepted operational model into a versioned API contract and test compatibility.
7. Configure secure hosting, authentication, durable monitoring, alerting, rollback and named operational ownership.

The [operational data export request](../DATA_EXPORT_REQUEST.md) and [data-owner outreach template](../DATA_OWNER_OUTREACH_TEMPLATE.md) support the first step.

## Honest demo deployment

See [deployment guide](DEPLOYMENT.md) for instructions to deploy the scaffold while keeping prediction endpoints unavailable. The current Render Blueprint is configuration only; no hosting account or live deployment has been verified by this project.
