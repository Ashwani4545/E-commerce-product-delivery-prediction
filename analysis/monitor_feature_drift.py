"""Compare order-time operational feature distributions between two periods.

PSI is a screening statistic, not a deployment decision by itself. This tool
accepts only the model-table fields produced by build_dispatch_dataset and
excludes identifiers, timestamps, and the target.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

NUMERIC = [
    "package_weight_kg", "package_length_cm", "package_width_cm",
    "package_height_cm", "order_dayofweek", "order_month", "backlog_count",
    "capacity_indicator", "recent_dispatched_orders",
    "recent_over_5_day_dispatch_rate", "warehouse_prior_dispatch_count",
    "warehouse_prior_over_5_day_rate", "carrier_prior_dispatch_count",
    "carrier_prior_over_5_day_rate",
]
CATEGORICAL = [
    "destination_region", "warehouse_id", "carrier_id", "service_level",
    "inventory_status_at_order", "carrier_route_id",
]


def _psi(expected: np.ndarray, actual: np.ndarray) -> float:
    expected = np.clip(expected.astype(float), 1e-6, None)
    actual = np.clip(actual.astype(float), 1e-6, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def numeric_psi(reference: pd.Series, current: pd.Series) -> float | None:
    ref = pd.to_numeric(reference, errors="coerce").dropna()
    cur = pd.to_numeric(current, errors="coerce").dropna()
    if ref.empty or cur.empty:
        return None
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, 11)))
    if len(edges) < 2:
        return 0.0 if np.isclose(ref.mean(), cur.mean()) else None
    edges[0], edges[-1] = -np.inf, np.inf
    ref_counts = np.histogram(ref, bins=edges)[0]
    cur_counts = np.histogram(cur, bins=edges)[0]
    return _psi(ref_counts / len(ref), cur_counts / len(cur))


def categorical_psi(reference: pd.Series, current: pd.Series) -> float | None:
    ref = reference.fillna("unknown").astype(str)
    cur = current.fillna("unknown").astype(str)
    if ref.empty or cur.empty:
        return None
    categories = sorted(set(ref) | set(cur))
    ref_counts = ref.value_counts(normalize=True).reindex(categories, fill_value=0).to_numpy()
    cur_counts = cur.value_counts(normalize=True).reindex(categories, fill_value=0).to_numpy()
    return _psi(ref_counts, cur_counts)


def compare_feature_drift(reference_path: Path, current_path: Path) -> dict:
    reference = pd.read_csv(reference_path)
    current = pd.read_csv(current_path)
    required = NUMERIC + CATEGORICAL
    for label, frame in (("reference", reference), ("current", current)):
        missing = sorted(set(required) - set(frame.columns))
        if missing:
            raise ValueError(f"{label} dataset is missing model feature columns: {missing}")
        if frame.empty:
            raise ValueError(f"{label} dataset has no rows.")
    results = {}
    for column in NUMERIC:
        value = numeric_psi(reference[column], current[column])
        results[column] = {"type": "numeric", "psi": round(value, 4) if value is not None else None}
    for column in CATEGORICAL:
        value = categorical_psi(reference[column], current[column])
        results[column] = {"type": "categorical", "psi": round(value, 4) if value is not None else None}
    available = [item["psi"] for item in results.values() if item["psi"] is not None]
    high = [name for name, item in results.items() if item["psi"] is not None and item["psi"] >= 0.2]
    return {
        "reference_rows": int(len(reference)),
        "current_rows": int(len(current)),
        "feature_psi": results,
        "features_at_or_above_0_2": high,
        "screening_status": "potential_shift_review" if high else "no_large_shift_detected_by_psi",
        "interpretation": "PSI >= 0.2 is a review flag only; investigate data quality and operational changes before drawing conclusions.",
        "features_scored": len(available),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--current", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compare_feature_drift(args.reference, args.current)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
