# LaDe-D Jilin last-mile ETA experiment

This is a **separate public-data research experiment**. It does not change or validate the repository's main order-to-warehouse-dispatch target.

## Results

See the committed [Jilin pilot results summary](../../reports/LADE_D_JILIN_PILOT_RESULTS.md) for the measured chronological holdout metrics and limitations. The downloadable JSON report and acquisition manifest are available from the [successful GitHub Actions run](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/runs/48360965457).

## Dataset and target

- Source: [Cainiao-AI/LaDe-D on Hugging Face](https://huggingface.co/datasets/Cainiao-AI/LaDe-D)
- Pilot split: `delivery_jl` (Jilin), approximately 31.4k records.
- Target: `delivery_time - accept_time`, measured in minutes.
- Source timestamps use `MM-DD HH:MM:SS` (the year is omitted in this split); the parser preserves month/day and time using a fixed reference year for duration calculations.
- Evaluation: chronological 80/20 split, sorted by `accept_time`.
- Baseline: training-period median duration.
- Candidate: random-forest regressor using acceptance-time and stop-area attributes.

The dataset describes last-mile courier task completion. It does **not** contain the project's warehouse order-created-to-dispatch target.

## 1. Install experiment dependencies

From the repository root:

```bash
python -m pip install -r requirements.txt -r requirements-experiments.txt
```

## 2. Download the small pilot split

```bash
python -m scripts.download_lade_pilot
```

The downloader writes the parquet file and a SHA-256 acquisition manifest under `data/external/lade_last_mile/raw/`. The raw folder is git-ignored. It does not download the complete 2.88 GB LaDe collection.

## 3. Run the experiment

```bash
python -m experiments.lade_last_mile.run_eta_experiment \
  --input data/external/lade_last_mile/raw/data/delivery_jl-00000-of-00001-a4fbefe3c368583c.parquet \
  --output reports/lade_last_mile_pilot.json
```

The report is local and git-ignored. Review the row counts, timestamp range, target percentiles and baseline comparison before interpreting metrics.

## Leakage controls

Predictors are restricted to task-acceptance time features and package-stop attributes (`city`, `region_id`, `aoi_id`, `aoi_type`, `lng`, `lat`). The experiment excludes courier identity, order/package identifiers, delivery timestamps, delivery GPS, acceptance GPS and `ds` (delivery-date context). This conservative choice avoids using fields that could be unavailable or only finalized after the prediction point.

Rows with invalid timestamps or non-positive durations are excluded and counted. No arbitrary upper-duration cap is applied. The chronological holdout is kept later in time than training.

## Important limitations

- One-city pilot only; no cross-city validation.
- Public benchmark only; not evidence that the main warehouse-dispatch target is predictable.
- No model artifact is saved or connected to the API.
- Check the [dataset card and terms](https://huggingface.co/datasets/Cainiao-AI/LaDe-D) before use. The Hub card declares Apache-2.0; retain attribution and cite the LaDe paper as instructed by the authors.

## Citation

Wu et al. (2023), *LaDe: The First Comprehensive Last-mile Delivery Dataset from Industry*, [arXiv:2306.10675](https://arxiv.org/abs/2306.10675).
