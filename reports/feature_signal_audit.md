# Feature Signal Audit

## Executive summary

The supplied workbook contains 10,000 records across 365 calendar days. The target is `dispatch_over_5_days = 1` when `(shipping_date - order_date).days > 5`; the project owner confirmed that `shipping_date` is the warehouse dispatch date. The seven observed elapsed-day values occur in near-equal counts, and the available checkout fields do not distinguish over-five-day dispatch from within-five-days-to-dispatch orders in chronological validation.

**Decision: do not deploy a predictor from this workbook.** More model tuning cannot manufacture operational information that is absent from the source data.

## Observed elapsed-day distribution

| Elapsed whole days | Records |
|---:|---:|
| 1 | 1,402 |
| 2 | 1,422 |
| 3 | 1,448 |
| 4 | 1,443 |
| 5 | 1,424 |
| 6 | 1,439 |
| 7 | 1,422 |

The target rate is 28.61%. The near-uniform duration counts are consistent with a target that may have been generated independently of the available business attributes; this is a hypothesis, not proof of how the dataset was created. Dataset provenance is undocumented.

## Chronological holdout feature ablations

The same first-80%/last-20% chronological holdout was used. Preprocessing was fitted on the training period only. Values are ROC-AUC / balanced accuracy at a 0.5 threshold.

| Feature set | Logistic Regression | Random Forest | Extra Trees |
|---|---:|---:|---:|
| Checkout-time features | 0.5076 / 0.4907 | 0.4940 / 0.4991 | 0.5102 / 0.5082 |
| + Payment method | 0.5026 / 0.4973 | 0.4858 / 0.4930 | 0.5031 / 0.4970 |
| + Raw customer/product IDs (diagnostic only) | 0.5068 / 0.4936 | 0.5046 / 0.5033 | 0.4924 / 0.4924 |
| + Prior-only customer/product history | 0.5026 / 0.4958 | — | 0.4783 / 0.4992 |

Payment method did not improve discrimination. Raw IDs are not recommended production features: they did not create meaningful lift and can encourage memorization. Prior-history rates use labels from strictly earlier calendar days; records on the same date are excluded from one another's history to prevent same-day leakage. These features also did not help.

The baseline pipeline's best ROC-AUC was 0.5102, effectively chance-level discrimination. Accuracy alone is misleading: an always-within-five-days-to-dispatch classifier already achieves 72.1% accuracy while missing every over-five-day dispatch order.

## Expanding time validation

Logistic Regression with checkout-time features plus payment method was trained on progressively larger past windows and tested on the next non-overlapping date block.

| Fold | Test period | Test rows | Over-five-day dispatch rate | ROC-AUC |
|---:|---|---:|---:|---:|
| 1 | 2024-06-20 to 2024-08-19 | 1,615 | 28.79% | 0.4731 |
| 2 | 2024-08-20 to 2024-10-19 | 1,655 | 27.73% | 0.4900 |
| 3 | 2024-10-20 to 2024-12-19 | 1,651 | 30.47% | 0.5046 |
| 4 | 2024-12-20 to 2025-02-18 | 1,692 | 29.02% | 0.4985 |
| 5 | 2025-02-19 to 2025-04-19 | 1,696 | 28.12% | 0.4980 |

No validation window demonstrates useful discrimination.

## Reproduce

From the repository root:

```bash
python -m analysis.feature_signal_audit --data data/ecommerce_orders_processed.xlsx
```

The command writes `reports/feature_signal_audit.json`. It is an investigation only and does not create a model artifact.

## What to collect next

See [Data Requirements](../DATA_REQUIREMENTS.md) for a proposed event-level schema, target definition, feature availability rules, and production acceptance gate.

## Caveats

- The target measures order-to-dispatch lead time only; it does not measure transit duration or customer arrival. The five-day cutoff is an analysis threshold, not a verified contractual SLA.
- Workbook provenance, generation method, and representativeness are unknown.
- These findings apply only to this workbook and the tested chronological splits.
