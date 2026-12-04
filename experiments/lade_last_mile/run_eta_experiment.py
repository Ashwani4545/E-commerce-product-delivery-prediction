"""Leakage-aware LaDe-D last-mile delivery-duration pilot.

Target: minutes from courier task acceptance to completed delivery.
This is a separate last-mile benchmark, not the warehouse-dispatch model.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


def parse_event_time(values: pd.Series) -> pd.Series:
    """Parse LaDe's 14-digit YYYYMMDDHHMMSS timestamps; accept ISO fallbacks."""
    text = values.astype("string").str.strip()
    compact = text.str.fullmatch(r"\d{14}", na=False)
    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    if compact.any():
        parsed.loc[compact] = pd.to_datetime(
            text.loc[compact], format="%Y%m%d%H%M%S", errors="coerce"
        )
    if (~compact).any():
        parsed.loc[~compact] = pd.to_datetime(
            text.loc[~compact], errors="coerce"
        )
    return parsed


def load_data(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError("Input must be CSV or Parquet. Install pyarrow for Parquet support.")


def prepare(raw: pd.DataFrame):
    required = {"accept_time", "delivery_time"}
    missing = sorted(required - set(raw.columns))
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = raw.copy()
    df["accept_ts"] = parse_event_time(df["accept_time"])
    df["delivery_ts"] = parse_event_time(df["delivery_time"])
    df["target_minutes"] = (
        df["delivery_ts"] - df["accept_ts"]
    ).dt.total_seconds() / 60

    input_rows = len(df)
    valid_timestamps = df["accept_ts"].notna() & df["delivery_ts"].notna()
    positive_duration = df["target_minutes"].gt(0)
    usable = valid_timestamps & positive_duration
    df = df.loc[usable].copy()
    if len(df) < 100:
        raise ValueError(
            f"Only {len(df)} valid positive-duration rows; at least 100 required."
        )

    X = pd.DataFrame(index=df.index)
    hour = df["accept_ts"].dt.hour + df["accept_ts"].dt.minute / 60
    weekday = df["accept_ts"].dt.dayofweek
    X["accept_hour_sin"] = np.sin(2 * np.pi * hour / 24)
    X["accept_hour_cos"] = np.cos(2 * np.pi * hour / 24)
    X["accept_weekday_sin"] = np.sin(2 * np.pi * weekday / 7)
    X["accept_weekday_cos"] = np.cos(2 * np.pi * weekday / 7)
    X["accept_month"] = df["accept_ts"].dt.month

    # Only fields available when the courier accepts the task are eligible.
    for column in ("city", "region_id", "aoi_type", "aoi_id"):
        if column in df.columns:
            X[column] = df[column].astype("string").fillna("unknown")
    for column in ("lng", "lat"):
        if column in df.columns:
            X[column] = pd.to_numeric(df[column], errors="coerce")

    ordered_index = df["accept_ts"].sort_values(kind="stable").index
    X = X.loc[ordered_index].reset_index(drop=True)
    y = df.loc[ordered_index, "target_minutes"].reset_index(drop=True)

    excluded = [
        "delivery_time", "delivery_gps_time", "delivery_gps_lat",
        "delivery_gps_lng", "ds (delivery-date context)", "courier_id",
        "order_id/package_id", "accept_gps_time", "accept_gps_lat",
        "accept_gps_lng",
    ]
    audit = {
        "input_rows": int(input_rows),
        "usable_rows": int(len(df)),
        "excluded_invalid_timestamp_or_nonpositive_duration": int(input_rows - len(df)),
        "acceptance_start": str(df["accept_ts"].min()),
        "acceptance_end": str(df["accept_ts"].max()),
        "target": "delivery_time - accept_time, in minutes",
        "target_percentiles_minutes": {
            str(q): round(float(y.quantile(q)), 3) for q in (0.5, 0.9, 0.95, 0.99)
        },
        "duplicate_order_id_rows": (
            int(df["order_id"].duplicated().sum()) if "order_id" in df.columns else None
        ),
        "features": list(X.columns),
        "excluded_fields": excluded,
        "chronological_sort": "accept_time ascending",
    }
    return X, y, audit


def build_model():
    def make_one_hot():
        # sparse_output is available in the project's supported sklearn range.
        return OneHotEncoder(handle_unknown="ignore", min_frequency=5)

    def make_preprocessor(X):
        numeric = X.select_dtypes(include="number").columns.tolist()
        categorical = [c for c in X.columns if c not in numeric]
        transformers = []
        if numeric:
            transformers.append((
                "numeric", SimpleImputer(strategy="median"), numeric
            ))
        if categorical:
            transformers.append((
                "categorical",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("onehot", make_one_hot()),
                ]),
                categorical,
            ))
        return ColumnTransformer(transformers)

    return make_preprocessor


def run(input_path: Path, output_path: Path):
    X, y, audit = prepare(load_data(input_path))
    cut = int(len(X) * 0.8)
    if cut < 50 or len(X) - cut < 20:
        raise ValueError("Insufficient rows for chronological 80/20 holdout.")

    X_train, X_test = X.iloc[:cut], X.iloc[cut:]
    y_train, y_test = y.iloc[:cut], y.iloc[cut:]

    preprocessor_factory = build_model()
    baseline = DummyRegressor(strategy="median")
    baseline.fit(np.zeros((len(y_train), 1)), y_train)
    baseline_pred = baseline.predict(np.zeros((len(y_test), 1)))

    numeric = X_train.select_dtypes(include="number").columns.tolist()
    categorical = [c for c in X_train.columns if c not in numeric]
    transformers = []
    if numeric:
        transformers.append(("numeric", SimpleImputer(strategy="median"), numeric))
    if categorical:
        transformers.append((
            "categorical",
            Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=5)),
            ]),
            categorical,
        ))
    model = Pipeline([
        ("preprocessor", ColumnTransformer(transformers)),
        ("regressor", RandomForestRegressor(
            n_estimators=250,
            min_samples_leaf=5,
            max_features=0.8,
            random_state=42,
            n_jobs=-1,
        )),
    ])
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)

    def metrics(actual, predicted):
        return {
            "mae_minutes": round(float(mean_absolute_error(actual, predicted)), 4),
            "median_absolute_error_minutes": round(
                float(median_absolute_error(actual, predicted)), 4
            ),
            "rmse_minutes": round(
                float(mean_squared_error(actual, predicted) ** 0.5), 4
            ),
            "r2": round(float(r2_score(actual, predicted)), 4),
        }

    baseline_metrics = metrics(y_test, baseline_pred)
    model_metrics = metrics(y_test, prediction)
    improvement = (
        (baseline_metrics["mae_minutes"] - model_metrics["mae_minutes"])
        / baseline_metrics["mae_minutes"] * 100
        if baseline_metrics["mae_minutes"] else None
    )
    result = {
        "experiment": "LaDe-D Jilin last-mile delivery-duration pilot",
        "dataset": "Cainiao-AI/LaDe-D, delivery_jl split",
        "dataset_file": input_path.name,
        "split": "chronological 80/20 by courier acceptance timestamp",
        "data_audit": audit,
        "metrics": {
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
            "median_baseline": baseline_metrics,
            "random_forest": model_metrics,
            "mae_improvement_over_baseline_pct": (
                round(float(improvement), 3) if improvement is not None else None
            ),
        },
        "interpretation": (
            "Compare the random-forest holdout MAE with the median baseline. "
            "A positive improvement is not, by itself, evidence of deployment readiness."
        ),
        "limitations": [
            "Last-mile courier duration is not order-to-warehouse-dispatch lead time.",
            "This is one city only; cross-city generalisation is not tested.",
            "Courier identity, order identifiers, delivery timestamps, delivery GPS, "
            "acceptance GPS and delivery-date context are excluded from predictors.",
            "The result is exploratory and is not connected to the production API.",
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument(
        "--output", type=Path,
        default=Path("reports/lade_last_mile_pilot.json"),
    )
    args = parser.parse_args()
    run(args.input, args.output)
