# Model Evaluation Report

## Dataset and target

- Source: `data/ecommerce_orders_processed.xlsx`
- Records: 10,000
- Input columns: 9 engineered pre-order features
- Target: `delivery_delayed = 1` when whole days between `order_date` and `shipping_date` are greater than 5
- Class distribution: 7,139 on-time (71.39%); 2,861 delayed (28.61%)
- Missing values: 0 across all 17 source columns
- Duplicate rows: 0
- `delivery_days` matches the date difference for 100% of rows; `delivery_delayed` matches `delivery_days > 5` for 100% of rows

## Leakage controls

`shipping_date`, `delivery_days`, `delivery_status`, and the target itself are excluded from model inputs. IDs and address strings are excluded. Only order-time price, quantity, derived order value, order weekday/month, category, customer segment, channel, and device type are used.

## Holdout setup

Stratified train/test split, 80%/20%, `random_state=42`. The holdout contains 2,000 records (1,428 on-time and 572 delayed). All preprocessing is fitted inside each training pipeline.

## Results

| Model | Accuracy | Balanced accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Majority baseline | 0.7140 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |
| Logistic Regression | 0.5195 | 0.5037 | 0.2893 | 0.4668 | 0.3572 | 0.4989 |
| Random Forest | 0.6550 | 0.5006 | 0.2878 | 0.1399 | 0.1882 | 0.4809 |
| Extra Trees | 0.5675 | 0.4985 | 0.2842 | 0.3374 | 0.3086 | 0.4922 |

### Confusion matrices

Rows are actual [on-time, delayed]; columns are predicted [on-time, delayed].

- Majority baseline: `[[1428, 0], [572, 0]]`
- Logistic Regression: `[[772, 656], [305, 267]]`
- Random Forest: `[[1230, 198], [492, 80]]`
- Extra Trees: `[[942, 486], [379, 193]]`

## Decision

No candidate demonstrates useful predictive discrimination. ROC-AUC values are at or below chance (0.5). The 71.4% accuracy of the majority baseline is caused by class imbalance and corresponds to zero recall for delayed orders. No model artifact should be deployed from this dataset.

The training script now saves a model only if a candidate reaches ROC-AUC >= 0.55 and improves on the baseline by more than 0.02. With this dataset, it intentionally produces no model artifact.

## Recommended data improvements

Acquire pre-dispatch features such as fulfilment centre, carrier/service level, inventory availability, promised delivery window, destination region, warehouse backlog, dispatch cutoff, and lagged carrier/route performance. Validate using a time-based holdout and, ideally, a separate external dataset.

## Caveat

The dataset provenance is not documented. Confirm whether `shipping_date` means dispatch or customer receipt: if it means dispatch, the target is order-to-dispatch lead time rather than end-to-end delivery delay. These metrics describe only this supplied workbook and this single stratified holdout; they do not establish real-world performance.
