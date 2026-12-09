# Project setup and readiness summary

This document supersedes the original setup checklist. It records the current verified repository state rather than claiming that a model or hosted service is ready.

## Implemented

- Python data validation, feature engineering and model evaluation workflows.
- FastAPI API and Streamlit UI scaffolding.
- Dockerfiles, Docker Compose and a Render Blueprint.
- Unit tests and GitHub Actions CI.
- A separate LaDe-D last-mile research benchmark, clearly isolated from the main dispatch target.
- Operational data templates, validation and leakage-aware feature builder.
- Data acquisition plan, [data export request](../DATA_EXPORT_REQUEST.md) and [outreach template](../DATA_OWNER_OUTREACH_TEMPLATE.md).

## Not yet completed / not verified

- No validated order-to-dispatch model artifact is approved or committed.
- No live Render deployment has been verified.
- No genuine operational OMS/WMS/carrier export has been supplied.
- No independent future-period validation on genuine operational data has passed.
- Durable production monitoring, alerting, authentication and operational ownership are not configured.

## Runtime behavior

The API can run without a model. `/health` can return HTTP 200 while `/ready` and `/predict` return HTTP 503. This is intentional and must not be described as a working prediction service.

## Current evidence and next action

The supplied workbook's checkout-time features perform close to chance on the chronological holdout. The next substantive requirement is genuine, authorized operational data with order timestamps, authoritative fulfilment events and historical warehouse snapshots.

Read [model evaluation](model_evaluation.md), [deployment guide](DEPLOYMENT.md), [deployment readiness report](DEPLOYMENT_REPORT.md) and the root [README](../README.md) before presenting deployment or model claims.
