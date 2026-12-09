# LaDe-D Jilin pilot — experiment results

**Status:** Completed successfully in GitHub Actions on 2026-12-09.  
**Workflow run:** [LaDe-D Last-Mile Pilot](https://github.com/Ashwani4545/E-commerce-product-delivery-prediction/actions/runs/48360965457)  
**Dataset:** [Cainiao-AI/LaDe-D](https://huggingface.co/datasets/Cainiao-AI/LaDe-D), Jilin `delivery_jl` split.

This is a separate last-mile courier-duration benchmark. It does **not** validate the repository's primary order-to-warehouse-dispatch model.

## Experiment setup

- Target: `delivery_time - accept_time`, in minutes.
- Input rows: 31,415.
- Usable rows: 31,365.
- Excluded rows: 50 (invalid timestamps or non-positive durations).
- Split: chronological 80/20 by courier acceptance time.
- Training rows: 25,092.
- Test rows: 6,273.
- Baseline: median duration calculated from the training period.
- Candidate: Random Forest regressor.
- Predictors: acceptance-time calendar features and stop-area attributes available at task acceptance.
- Excluded: courier/order identifiers, delivery timestamps, delivery GPS, acceptance GPS, and delivery-date context.

The source timestamps are formatted as `MM-DD HH:MM:SS` and omit the year. The parser uses 2000 as a reference year to calculate durations and order timestamps; **2000 is not claimed to be the actual collection year**.

## Holdout results

| Metric | Median baseline | Random Forest |
|---|---:|---:|
| MAE | 105.374 min | 81.1002 min |
| Median absolute error | 83.000 min | 53.6483 min |
| RMSE | 143.386 min | 119.440 min |
| R² | -0.0564 | 0.2670 |

**MAE improvement over baseline: 23.036%.**

The candidate outperformed the median baseline on this one-city chronological holdout. This is an exploratory result, not evidence of deployment readiness.

## Limitations and interpretation

1. This is one city (Jilin); cross-city and cross-period generalisation are not established.
2. The benchmark measures courier acceptance-to-delivery duration, not warehouse order-created-to-dispatch lead time.
3. The source omits calendar years, so year-specific or cross-year generalisation cannot be evaluated from these timestamps alone.
4. The experiment does not save a production model artifact and is not connected to the API.
5. The dataset card and its terms must be reviewed before use or redistribution.

## Reproducibility

The GitHub Actions workflow downloads the selected dataset file, records a SHA-256 acquisition manifest, runs the experiment, and uploads the JSON report and manifest as the `lade-last-mile-pilot-results` artifact (30-day retention).

Raw dataset files and generated JSON reports are intentionally not committed to the repository.

## Citation

Wu et al. (2023), *LaDe: The First Comprehensive Last-mile Delivery Dataset from Industry*, [arXiv:2306.10675](https://arxiv.org/abs/2306.10675).
