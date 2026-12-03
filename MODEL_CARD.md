# Model Card: Order-to-Dispatch Lead-Time Risk

## Status

**Research and evaluation only. No model is currently approved for inference.**

The training pipeline intentionally does not save a model artifact because the supplied dataset's checkout-time features perform at approximately chance level on the chronological holdout.

## Intended use

The repository demonstrates a leakage-aware tabular ML workflow, evaluation reporting, a FastAPI inference contract, and a Streamlit integration. It is not currently suitable for operational dispatch decisions, customer notifications, carrier selection, or fulfilment decisions.

## Target definition

The project owner confirmed that `shipping_date` is the warehouse dispatch date. The target is `dispatch_over_5_days = 1` when the whole-day difference between `order_date` and `shipping_date` is greater than five days.

**Important semantic limitation:** this measures order-to-dispatch lead time only, not transit duration or customer arrival. The five-day cutoff is an analysis threshold inherited from the workbook, not a confirmed contractual SLA.

## Data

- Supplied workbook: 10,000 records, 17 columns
- Missing values and duplicate rows: none found in the supplied workbook
- Class distribution: 71.39% within five days to dispatch and 28.61% over five days to dispatch
- Data provenance and collection methodology: not documented
- Dataset realism and representativeness: not independently established

## Features

The current candidate feature set contains unit price, quantity, derived order value, order weekday/month, product category, customer segment, sales channel, and device type.

Shipping date, elapsed order-to-dispatch days, delivery status, target, identifiers, and address strings are excluded to reduce leakage and privacy risk.

## Evaluation

A single chronological 80/20 holdout was used. Five candidate classifiers were compared. ROC-AUC ranged from 0.4839 to 0.5102, and average precision ranged from 0.2729 to 0.3039 against a 0.279 test positive rate. None passed the internal model acceptance gate. The majority baseline achieved 0.5000 ROC-AUC and 0.7210 accuracy while detecting none of the test orders taking more than five days to dispatch.

These results do not support a useful predictor. A single holdout is not a substitute for repeated rolling-origin validation or independent external validation.

## Risks and limitations

- Dataset provenance and representativeness are undocumented.
- Dataset provenance is undocumented and the data may be synthetic.
- Current features may not capture fulfilment or carrier conditions.
- No external operational dataset is currently available. The repository now includes a separate operational feature builder, candidate-model training pipeline, independent future-period acceptance gate, aggregate API request metrics, and delayed-outcome monitoring script. These are scaffolding only until genuine data are supplied and the external validation gate passes.
- The current results must not be generalized to a real retailer or logistics network.

## Conditions before deployment

1. Obtain documented, representative operational data with authoritative dispatch events.
2. Add legitimate pre-decision features such as fulfilment centre, carrier/service level, inventory availability, dispatch cutoff, backlog, and lagged route performance.
3. Use rolling chronological validation and an untouched external test set.
4. Evaluate calibration, operating thresholds, segment performance, drift, and business costs.
5. Obtain data-owner, privacy, security, and business approval.
6. Only then integrate the operational model artifact into the API schema, version, monitor, and deploy an accepted model.
