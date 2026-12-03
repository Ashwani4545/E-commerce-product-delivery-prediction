# Model Evaluation Report

## Dataset and target

- Source: `data/ecommerce_orders_processed.xlsx`
- Records: 10,000
- Provisional arithmetic target: whole days between `order_date` and `shipping_date` are greater than 5; source meaning of `shipping_date` is unconfirmed
- Class distribution: 7,139 on-time (71.39%); 2,861 delayed (28.61%)
- Missing values: 0 across all 17 source columns
- Duplicate rows: 0
- `delivery_days` matches the date difference for 100% of rows; `delivery_delayed` matches `delivery_days > 5` for 100% of rows

## Leakage controls

`shipping_date`, `delivery_days`, `delivery_status`, and the target itself are excluded from model inputs. IDs and address strings are excluded. Only order-time price, quantity, derived order value, order weekday/month, category, customer segment, channel, and device type are used.

## Holdout setup

Chronological holdout: first 80% of records by `order_date` for training, final 20% for testing. No shuffle is used. The test period contains 2,000 records (1,442 on-time and 558 delayed). All preprocessing is fitted only on the training period.

## Results

| Model | Accuracy | Balanced accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Majority baseline | 0.7210 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |
| Logistic Regression | 0.5000 | 0.4907 | 0.2712 | 0.4695 | 0.3438 | 0.5076 |
| Random Forest | 0.6555 | 0.4991 | 0.2765 | 0.1452 | 0.1904 | 0.4940 |
| Extra Trees | 0.5775 | 0.5082 | 0.2887 | 0.3513 | 0.3169 | 0.5102 |

### Confusion matrices

Rows are actual [on-time, delayed]; columns are predicted [on-time, delayed].

- Majority baseline: `[[1442, 0], [558, 0]]`
- Logistic Regression: `[[738, 704], [296, 262]]`
- Random Forest: `[[1230, 212], [477, 81]]`
- Extra Trees: `[[959, 483], [362, 196]]`

## Decision

No candidate demonstrates useful predictive discrimination. ROC-AUC values are close to chance (0.49–0.51). The 72.1% accuracy of the majority baseline is caused by class imbalance and corresponds to zero recall for delayed orders. No model artifact should be deployed from this dataset.

The training script saves a model only if a candidate reaches ROC-AUC >= 0.55 and improves on the baseline by more than 0.02. With this dataset, it intentionally produces no model artifact.

See the [extended feature signal audit](feature_signal_audit.md) for payment-method and identifier ablations, prior-only history features, and expanding time validation.

## Recommended data improvements

Acquire pre-dispatch features such as fulfilment centre, carrier/service level, inventory availability, promised delivery window, destination region, warehouse backlog, dispatch cutoff, and lagged carrier/route performance. Validate using a time-based holdout and, ideally, a separate external dataset.

## Caveat

The dataset provenance is not documented. `shipping_date` meaning is unconfirmed, and `Pending`, `Shipped`, and `Returned` rows are not proof of completed delivery. Treat these metrics as a study of the supplied interval label only, not customer delivery performance. These metrics describe only this supplied workbook and this single chronological holdout; they do not establish real-world performance.
