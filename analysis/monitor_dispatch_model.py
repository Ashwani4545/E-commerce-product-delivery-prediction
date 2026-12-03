"""Evaluate delayed dispatch outcomes against previously logged predictions.

Input CSV columns: order_id, prediction_at, probability, dispatched_at.
A blank dispatched_at means the order is not yet observed and is excluded from
classification metrics (right-censored); it is never silently labelled 0.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    average_precision_score, brier_score_loss, precision_score,
    recall_score, roc_auc_score,
)

REQUIRED = ["order_id", "prediction_at", "probability", "dispatched_at"]


def _parse_timestamps(series: pd.Series, name: str, allow_blank: bool = False):
    raw = series.astype("string").str.strip()
    present = raw.notna() & raw.ne("")
    has_zone = raw[present].str.contains(r"(?:Z|[+-]\d{2}:\d{2})$", regex=True, na=False)
    if not has_zone.all():
        raise ValueError(f"{name} must use ISO-8601 timestamps with explicit timezone offsets.")
    parsed = pd.to_datetime(raw.where(present), utc=True, errors="coerce")
    if parsed[present].isna().any():
        raise ValueError(f"{name} contains invalid timestamps.")
    if not allow_blank and parsed.isna().any():
        raise ValueError(f"{name} cannot be blank.")
    return parsed


def evaluate_prediction_log(path: Path, threshold_days: int = 5) -> dict:
    frame = pd.read_csv(path, dtype={"order_id": "string"})
    missing = sorted(set(REQUIRED) - set(frame.columns))
    if missing:
        raise ValueError(f"Prediction log is missing columns: {missing}")
    if frame.empty:
        raise ValueError("Prediction log contains no records.")
    if frame.order_id.isna().any() or frame.order_id.duplicated().any():
        raise ValueError("order_id must be present and unique per prediction.")
    frame = frame.copy()
    frame["_prediction_at"] = _parse_timestamps(frame.prediction_at, "prediction_at")
    frame["_dispatched_at"] = _parse_timestamps(
        frame.dispatched_at, "dispatched_at", allow_blank=True
    )
    frame["probability"] = pd.to_numeric(frame.probability, errors="coerce")
    if frame.probability.isna().any() or not frame.probability.between(0, 1).all():
        raise ValueError("probability must be numeric and between 0 and 1.")
    observed = frame.loc[frame._dispatched_at.notna()].copy()
    if (observed._dispatched_at < observed._prediction_at).any():
        raise ValueError("A dispatch outcome cannot occur before its prediction timestamp.")
    observed["actual_dispatch_over_threshold"] = (
        (observed._dispatched_at - observed._prediction_at).dt.total_seconds()
        // 86400 > threshold_days
    ).astype(int)
    y = observed.actual_dispatch_over_threshold
    p = observed.probability
    metrics = None
    if len(observed) and y.nunique() == 2:
        metrics = {
            "roc_auc": round(float(roc_auc_score(y, p)), 4),
            "average_precision": round(float(average_precision_score(y, p)), 4),
            "brier_score": round(float(brier_score_loss(y, p)), 4),
            "precision_at_0_5": round(float(precision_score(y, p >= 0.5, zero_division=0)), 4),
            "recall_at_0_5": round(float(recall_score(y, p >= 0.5, zero_division=0)), 4),
        }
    return {
        "predictions_received": int(len(frame)),
        "outcomes_observed": int(len(observed)),
        "outcomes_pending_or_missing": int(len(frame) - len(observed)),
        "threshold_days": threshold_days,
        "positive_rate_observed": round(float(y.mean()), 4) if len(y) else None,
        "mean_predicted_probability_observed": round(float(p.mean()), 4) if len(p) else None,
        "metrics": metrics,
        "monitoring_status": (
            "metrics_available" if metrics is not None
            else "waiting_for_more_labelled_outcomes_or_both_classes"
        ),
        "note": "Unobserved dispatch outcomes are right-censored and excluded, not labelled as on-time.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--threshold-days", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate_prediction_log(args.predictions, args.threshold_days)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
