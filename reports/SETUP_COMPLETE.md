# Project Readiness Report

## Current status: application scaffold ready; predictive model not validated

This repository contains a reproducible data-preparation and model-evaluation pipeline, a FastAPI service, a Streamlit client, Docker configuration, tests and a GitHub Actions workflow.

The supplied dataset has 10,000 rows and 17 columns. The target `delivery_delayed` is exactly equivalent to whether the whole-day difference between `shipping_date` and `order_date` exceeds five days. Those post-outcome fields are excluded from model inputs.

A chronological 80/20 holdout was used. Logistic Regression, Random Forest and Extra Trees scored approximately 0.49–0.51 ROC-AUC, close to chance. The majority baseline achieved 72.1% accuracy by predicting every order as on-time, but had zero recall for delayed orders.

## Deployment decision

No trained model is shipped or claimed to be production-ready. The training script enforces a minimum ROC-AUC of 0.55 and a minimum 0.02 improvement over the majority baseline before writing a model artifact.

## Remaining requirements

- Confirm whether `shipping_date` is dispatch or customer-receipt date.
- Obtain meaningful pre-dispatch operational features.
- Validate against a later and independent dataset.
- Reassess calibration and business-specific false-positive/false-negative costs.

See [model evaluation](model_evaluation.md) for the complete metrics and [deployment instructions](DEPLOYMENT.md) for running the application.
