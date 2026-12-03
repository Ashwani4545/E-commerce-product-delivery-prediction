# Deployment guide

## Current deployment status

This repository includes a Render Blueprint in `render.yaml` for a demo deployment. No live hosting environment has been connected or deployed from this repository.

**Important:** there is currently no validated model artifact. A deployed API process can serve `/health`, but `/ready` and `/predict` must remain unavailable (HTTP 503). Do not describe this as a live prediction service.

## Deploy the honest demo scaffold

1. Push the repository to GitHub.
2. In Render, create a new Blueprint and select this repository.
3. Review the two Docker web services before applying the Blueprint.
4. Wait for both services to build.
5. Open the UI URL and confirm that it displays the model-unavailable notice.
6. Check the API `/health` endpoint (expected HTTP 200) and `/ready` endpoint (expected HTTP 503 until a validated artifact exists).
7. Keep the UI/API origins in `CORS_ALLOW_ORIGINS` aligned if the generated service URLs differ from the defaults in `render.yaml`.

The free tier may sleep when idle and may have cold starts. Confirm current platform pricing and limits before relying on it.

## Deploy an actual predictor later

Do not add a model file merely to make the readiness check green. First obtain genuine operational data, confirm the SLA definition, build leakage-safe features, pass chronological internal evaluation, and pass the independent future validation gate:

```bash
python -m pipelines.train \
  --data data/ecommerce_orders_processed.xlsx \
  --external-validation-data data/independent_future_orders.xlsx \
  --threshold-days 5
```

The enriched operational training pipeline writes a separate `operational_dispatch_model.joblib` artifact. That artifact is not yet wired into the current demo API request schema; do not point the current API at it. API schema/model integration is a separate engineering step after the source data and model are accepted. The current API artifact path is reserved for the original workbook feature contract and remains absent unless that exact pipeline passes its own external validation gate.

Protect model artifacts and deployment credentials; never commit secrets.
