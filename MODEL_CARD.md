# Model Card: E-Commerce Logistics SLA Risk

## Status

**Research and evaluation only. No model is currently approved for inference.**

The training pipeline intentionally does not save a model artifact because the supplied dataset's checkout-time features perform at approximately chance level on the chronological holdout.

## Intended use

The repository demonstrates a leakage-aware tabular ML workflow, evaluation reporting, a FastAPI inference contract, and a Streamlit integration. It is not currently suitable for operational delivery promises, customer notifications, carrier selection, or fulfilment decisions.

## Target definition

The supplied workbook currently supports only a provisional label: the whole-day difference between `order_date` and `shipping_date` is greater than five days. The source meaning of `shipping_date` is unconfirmed, and the workbook includes non-delivered statuses (`Pending`, `Shipped`, `Returned`).

**Important semantic limitation:** do not describe this as customer delivery lateness until the source owner confirms that `shipping_date` is actual proof-of-delivery and confirms which records are eligible completed deliveries. If it is dispatch, this is an order-to-dispatch SLA label.

## Data

- Supplied workbook: 10,000 records, 17 columns
- Missing values and duplicate rows: none found in the supplied workbook
- Class distribution: 71.39% on-time and 28.61% delayed
- Data provenance and collection methodology: not documented
- Dataset realism and representativeness: not independently established

## Features

The current candidate feature set contains unit price, quantity, derived order value, order weekday/month, product category, customer segment, sales channel, and device type.

Shipping date, elapsed delivery days, delivery status, target, identifiers, and address strings are excluded to reduce leakage and privacy risk.

## Evaluation

A single chronological 80/20 holdout was used. Candidate ROC-AUC values ranged from 0.4940 to 0.5102. The majority baseline achieved 0.5000 ROC-AUC and 0.7210 accuracy while detecting none of the delayed test examples.

These results do not support a useful predictor. A single holdout is not a substitute for repeated rolling-origin validation or independent external validation.

## Risks and limitations

- The target's business meaning is unresolved.
- Dataset provenance is undocumented and the data may be synthetic.
- Current features may not capture fulfilment or carrier conditions.
- No calibration, subgroup fairness, drift, or external validation study has been completed.
- The current results must not be generalized to a real retailer or logistics network.

## Conditions before deployment

1. Confirm target semantics and completed-order eligibility with the source owner; obtain documented, representative operational data.
2. Add legitimate pre-decision features such as fulfilment centre, carrier/service level, inventory availability, promised window, backlog, and lagged route performance.
3. Use rolling chronological validation and an untouched external test set.
4. Evaluate calibration, operating thresholds, segment performance, drift, and business costs.
5. Obtain data-owner, privacy, security, and business approval.
6. Only then train, version, monitor, and deploy an accepted model.
