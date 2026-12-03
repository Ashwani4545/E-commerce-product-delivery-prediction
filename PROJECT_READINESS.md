# Seven-task project readiness tracker

Last reviewed: 2026-12-03\n\nLatest verified GitHub Actions run: [26 tests passed; training/evaluation and feature audit successful](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/runs/47170611024).

| # | Workstream | Repository work | Remaining dependency |
|---:|---|---|---|
| 1 | Genuine operational data | Source schemas, acquisition plan, validation and dispatch-event feature builder are committed. | Export real, authorized OMS/WMS/carrier records; no synthetic data will be substituted. |
| 2 | Business SLA confirmation | Dispatch semantics are documented; the current five-day target is explicitly marked analytical, not contractual. | Business owner must approve calendar/business-day clock, start event, exceptions and split-shipment policy. |
| 3 | Operational feature engineering | Builder adds order-time warehouse/carrier/inventory/package features, as-of warehouse snapshots and strictly prior history. | Populate with real data and verify feature definitions with the source owner. |
| 4 | Stronger model experiments | Five ML candidates plus a prior baseline; ROC-AUC, average precision and Brier score; separate operational trainer. | Current workbook remains near chance; operational model needs real enriched data. |
| 5 | Independent future validation | Both training paths require a strictly later external dataset before saving an artifact; operational path also rejects reused order IDs. | Supply a separate future-period labelled export. |
| 6 | Deployment | Render Blueprint, Docker port binding, API/UI services, health checks and deploy-after-CI configuration are committed. | Connect a Render account and deploy the demo scaffold; do not enable predictions until a validated model is integrated into the API contract. |
| 7 | Monitoring and logging | Aggregate API metrics, privacy-minimized prediction logs, delayed-outcome evaluation and PSI feature-drift screening are committed. | Connect durable log/metrics storage, feed actual dispatch outcomes, set alert thresholds and assign operational ownership. |

## Current model evidence

The supplied 10,000-row workbook was re-evaluated with five candidate classifiers. ROC-AUC ranged from 0.4839 to 0.5102 on the chronological holdout. No candidate passed the internal gate; no model artifact is approved or shipped.

## Manual GitHub presentation steps

The connected GitHub integration used for this work can update repository files but does not expose repository About metadata editing. Apply the suggested description and topics in REPOSITORY_ABOUT.md manually. Add genuine screenshots only after running the application; see docs/screenshots/README.md.

## Release rule

Do not mark the project production-ready until the source data, business target, external validation, API/model schema integration, live deployment and durable monitoring are all verified.
