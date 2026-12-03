# Model Evaluation Report: Order-to-Dispatch Lead Time

## Dataset and target

- Source: `data/ecommerce_orders_processed.xlsx`
- Records: 10,000
- Target: `dispatch_over_5_days = 1` when whole days from order placement (`order_date`) to warehouse dispatch (`shipping_date`) are greater than 5
- Class distribution: 7,139 within five days (71.39%); 2,861 over five days (28.61%)
- Missing values: 0 across all 17 source columns
- Duplicate rows: 0
- Legacy `delivery_days` matches order-to-dispatch days; legacy `delivery_delayed` matches the canonical target for 100% of rows

## Leakage controls

`shipping_date`, `delivery_days`, `delivery_status`, and the target itself are excluded from model inputs. IDs and address strings are excluded. Only order-time price, quantity, derived order value, order weekday/month, category, customer segment, channel, and device type are used.

## Holdout setup

Chronological holdout: first 80% of records by `order_date` for training, final 20% for testing. No shuffle is used. The test period contains 2,000 records (1,442 within five days and 558 over five days). All preprocessing is fitted only on the training period.

## Results

| Model | Accuracy | Balanced accuracy | Precision | Recall | F1 | ROC-AUC | Avg. precision | Brier score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Prior/majority baseline | 0.7210 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0.2790 | 0.2790 |
| Logistic Regression | 0.5000 | 0.4907 | 0.2712 | 0.4695 | 0.3438 | 0.5076 | 0.3039 | 0.2507 |
| Random Forest | 0.5915 | 0.5008 | 0.2801 | 0.2957 | 0.2877 | 0.4959 | 0.2858 | 0.2401 |
| Extra Trees | 0.5775 | 0.5082 | 0.2887 | 0.3513 | 0.3169 | 0.5102 | 0.2875 | 0.2422 |
| Gradient Boosting | 0.7210 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.4919 | 0.2929 | 0.2022 |
| HistGradientBoosting | 0.7170 | 0.4989 | 0.2143 | 0.0054 | 0.0105 | 0.4839 | 0.2729 | 0.2064 |

### Confusion matrices

Rows are actual [within five days, over five days]; columns are predicted [within five days, over five days].

- Majority baseline: `[[1442, 0], [558, 0]]`
- Logistic Regression: `[[738, 704], [296, 262]]`
- Random Forest: `[[1018, 424], [393, 165]]`
- Extra Trees: `[[959, 483], [362, 196]]`
- Gradient Boosting: `[[1442, 0], [558, 0]]`
- HistGradientBoosting: `[[1431, 11], [555, 3]]`

## Decision

No candidate demonstrates useful predictive discrimination for order-to-dispatch lead time. ROC-AUC values are close to chance (0.4839–0.5102). Average precision is also weak (0.2729–0.3039) relative to the test positive rate (0.279). Brier scores are reported as probability-error diagnostics, not evidence of discrimination. The 72.1% accuracy of the majority baseline is caused by class imbalance and corresponds to zero recall for orders taking more than five days to dispatch. No model artifact should be deployed from this dataset.

The training script saves a model only if a candidate reaches ROC-AUC >= 0.55 and improves on the baseline by more than 0.02. With this dataset, it intentionally produces no model artifact.

See the [extended feature signal audit](feature_signal_audit.md) for payment-method and identifier ablations, prior-only history features, and expanding time validation.

## Recommended data improvements

Acquire order-time features such as fulfilment centre, carrier/service level, inventory availability, destination region, warehouse backlog, dispatch cutoff, package characteristics, and lagged carrier/warehouse dispatch performance. Validate using a time-based holdout and, ideally, a separate external dataset.

## Caveat

These metrics describe order-to-dispatch lead time only; they do not measure transit duration or customer arrival. The five-day cutoff is an analysis threshold, not a verified contractual SLA. These metrics describe only this supplied workbook and this single chronological holdout; they do not establish real-world performance.
