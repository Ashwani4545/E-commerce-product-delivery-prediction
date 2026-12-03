# Order-to-Dispatch Project Readiness Report

## Current status: application scaffold ready; predictive model not validated

This repository contains a reproducible data-preparation and model-evaluation pipeline, a FastAPI service, a Streamlit client, Docker configuration, tests and a GitHub Actions workflow.

The supplied dataset has 10,000 rows and 17 columns. The project owner confirmed that `shipping_date` is the warehouse dispatch date. The canonical target `dispatch_over_5_days` is 1 when the whole-day difference between dispatch and order placement exceeds five days. The workbook's `delivery_delayed` is a legacy source-column name for this dispatch target.

A chronological 80/20 holdout was used. Logistic Regression, Random Forest and Extra Trees scored approximately 0.49–0.51 ROC-AUC, close to chance. The majority baseline achieved 72.1% accuracy by predicting every order as within-five-days-to-dispatch, but had zero recall for orders taking more than five days to dispatch.

## Deployment decision

No trained model is shipped or claimed to be production-ready. The training script enforces a minimum ROC-AUC of 0.55 and a minimum 0.02 improvement over the majority baseline before writing a model artifact.

## Remaining requirements

- Obtain representative order-time operational features and independent validation data.

- Validate against a later and independent dataset.
- Reassess calibration and business-specific false-positive/false-negative costs.

See [model evaluation](model_evaluation.md) for the complete metrics and [deployment instructions](DEPLOYMENT.md) for running the application.
