# Public dataset acquisition and evaluation plan

This catalogue identifies public datasets that can support reproducible supplementary experiments. **None of them is a substitute for the project's own operational OMS/WMS data or its independent future-period validation set.** Keep every public dataset in a separate experiment namespace and report results separately.

## Recommended order

| Priority | Dataset | What it contains | Suitable use here | Important limitation |
|---|---|---|---|---|
| 1 | [LaDe — Cainiao-AI on Hugging Face](https://huggingface.co/datasets/Cainiao-AI/LaDe) | Industry last-mile package delivery data with package/task events and courier trajectories; 10.677 million packages across six months, according to the dataset paper/site. | Separate research experiment for last-mile ETA, courier/task event modelling and spatiotemporal features. | This is downstream delivery/courier activity, not the same as order-to-warehouse-dispatch. Do not relabel it as this project's dispatch target. Review the dataset terms and citation instructions before use. The Hugging Face dataset card declares Apache-2.0, while its README also asks users to read the dataset terms. |
| 2 | [DataCo Smart Supply Chain — Mendeley Data v5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) | Structured supply-chain, sales and commercial-distribution records, plus a data dictionary and clickstream file. | Supplementary supply-chain analysis and a separate delivery-risk classification experiment, after auditing columns and event timing. | The source is line-item oriented; aggregate to order level carefully. Do not use actual shipment/delivery dates, status, or risk labels as predictors at checkout. Dataset licence is CC BY 4.0; cite Constante, Silva and Pereira (2019), DOI 10.17632/8gx2fvg2k6.5. |
| 3 | [Brazilian E-Commerce Public Dataset by Olist — Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) | Approximately 100k orders across related order, item, customer, seller, payment, review and geolocation tables. | Separate order-to-customer-delivery analysis; practice multi-table joins, temporal splits, geographic features and late-delivery evaluation. | This measures customer delivery, not warehouse dispatch. Delivery/approval/status/review fields recorded after purchase must not enter checkout-time features. Check the current Kaggle dataset terms before redistribution or reuse. |

## Recommended first experiment: LaDe

LaDe is the strongest public research dataset for event-rich last-mile delivery work. The project paper describes 10.677 million packages, 21,000 couriers and six months of operations. It provides package information and task events with time/location information.

Suggested experiment (keep separate from the current dispatch project):

1. Download only the delivery subset needed for an initial pilot, not the full multi-gigabyte collection.
2. Read the dataset card and terms before downloading or redistributing.
3. Inspect each city file's schema, timestamps, missingness and event ordering.
4. Define a task-specific ETA or delivery-duration target from documented event timestamps.
5. Build a time-based split by event/order time; group related packages/orders to prevent entity leakage.
6. Exclude future task events, future GPS points and post-outcome fields from predictors.
7. Compare a naive historical/time-of-day baseline with simple tree models before trying complex spatiotemporal models.
8. Publish a separate report explicitly labelled **LaDe last-mile research experiment**. Do not merge its metrics with the current workbook's order-to-dispatch results.

## Selected pilot acquisition: LaDe-D Jilin split

The repository now uses the separately packaged [Cainiao-AI/LaDe-D dataset](https://huggingface.co/datasets/Cainiao-AI/LaDe-D) for the first reproducible pilot, rather than trying to use the mixed-schema CSV collection in the original LaDe repository. Its `delivery_jl` Parquet split contains approximately 31.4k rows and is small enough for a first local experiment. The documented fields include courier acceptance and delivery timestamps, stop-area attributes and courier identifiers. See the [dataset card and schema](https://huggingface.co/datasets/Cainiao-AI/LaDe-D).

The experiment target is courier task duration: `delivery_time - accept_time`. It uses a chronological holdout and excludes delivery-time/GPS fields, acceptance GPS fields, courier/order identifiers and `ds` (delivery-date context) from predictors. It is a standalone last-mile ETA benchmark, not warehouse-dispatch validation. The code and local acquisition steps are in [experiments/lade_last_mile/README.md](experiments/lade_last_mile/README.md).

## Data acquisition procedure

For each public source:

- Save the original source URL, retrieval date, version, licence/terms, citation and checksum in the experiment notes.
- Keep raw files under an ignored local folder such as `data/external/la_de/raw/`; do not commit large raw datasets or personal data.
- Preserve source files unchanged. Create derived tables in a separate processed folder.
- Record row counts, date range, entity grain, target definition, exclusions and any filtering.
- Check for duplicated entities, invalid timestamps, target leakage and train/test overlap.
- Use chronological evaluation and a frozen test window.
- Do not use a public dataset's test split as this project's independent future validation set.

## What public data cannot solve

The current project predicts whether an order takes more than five whole days from order placement to warehouse dispatch. Public last-mile datasets generally describe courier pickup/delivery activity; public e-commerce datasets often describe customer delivery. Those are related but different operational stages.

To validate this project's actual target, still request genuine, authorized OMS/WMS exports containing order-created timestamps and authoritative warehouse dispatch/handover events, plus a separate later period. A public benchmark can demonstrate engineering and modelling skills, but it cannot prove that this project's target is predictable in the user's actual operating environment.

## Sources and citations

- Wu et al. (2023), *LaDe: The First Comprehensive Last-mile Delivery Dataset from Industry*, [dataset website](https://cainiaoai.github.io/LaDe-website/) and [paper](https://arxiv.org/abs/2306.10675).
- Constante, F., Silva, F. and Pereira, A. (2019), *DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS*, Mendeley Data v5, [DOI: 10.17632/8gx2fvg2k6.5](https://doi.org/10.17632/8gx2fvg2k6.5).
- Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
