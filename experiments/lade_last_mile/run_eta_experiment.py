"""Leakage-aware LaDe last-mile delivery-duration pilot."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

def _time(s):
    return pd.to_datetime(s, errors="coerce")

def load_data(path):
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError("Input must be CSV or Parquet.")

def prepare(raw):
    required = {"accept_time", "delivery_time"}
    missing = sorted(required - set(raw.columns))
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    df = raw.copy()
    df["accept_ts"] = _time(df["accept_time"])
    df["delivery_ts"] = _time(df["delivery_time"])
    df["target_minutes"] = (df["delivery_ts"] - df["accept_ts"]).dt.total_seconds() / 60
    n0 = len(df)
    df = df.dropna(subset=["accept_ts", "delivery_ts", "target_minutes"])
    df = df[df["target_minutes"].between(0, 10080)].copy()
    if len(df) < 100:
        raise ValueError(f"Only {len(df)} valid rows; at least 100 required.")
    X = pd.DataFrame(index=df.index)
    X["accept_hour"] = df.accept_ts.dt.hour
    X["accept_weekday"] = df.accept_ts.dt.dayofweek
    X["accept_month"] = df.accept_ts.dt.month
    X["accept_hour_sin"] = np.sin(2*np.pi*X.accept_hour/24)
    X["accept_hour_cos"] = np.cos(2*np.pi*X.accept_hour/24)
    for c in ("city", "region_id", "aoi_type"):
        if c in df:
            X[c] = df[c].astype("string").fillna("unknown")
    for c in ("lng", "lat"):
        if c in df:
            X[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("time_window_start", "time_window_end"):
        if c in df:
            ts = _time(df[c])
            X[c+"_hour"] = ts.dt.hour
            X[c+"_minute"] = ts.dt.minute
    order = df.accept_ts.sort_values().index
    audit = {"input_rows": int(n0), "usable_rows": int(len(df)),
             "excluded_rows": int(n0-len(df)),
             "acceptance_start": str(df.accept_ts.min()),
             "acceptance_end": str(df.accept_ts.max()),
             "target": "delivery_time - accept_time (minutes)",
             "features": list(X.columns),
             "excluded_after_acceptance_or_identifiers": [
                 "delivery_time", "delivery_gps_time", "delivery_gps_lat",
                 "delivery_gps_lng", "accept_gps_time", "accept_gps_lat",
                 "accept_gps_lng", "courier_id", "order_id"]}
    return X.loc[order].reset_index(drop=True), df.loc[order, "target_minutes"].reset_index(drop=True), audit

def run(input_path, output_path):
    X, y, audit = prepare(load_data(input_path))
    cut = int(len(X)*0.8)
    if cut < 50 or len(X)-cut < 20:
        raise ValueError("Insufficient rows for chronological 80/20 holdout.")
    Xtr, Xte, ytr, yte = X.iloc[:cut], X.iloc[cut:], y.iloc[:cut], y.iloc[cut:]
    nums = X.select_dtypes(include="number").columns.tolist()
    cats = [c for c in X.columns if c not in nums]
    steps = []
    if nums: steps.append(("numeric", SimpleImputer(strategy="median"), nums))
    if cats:
        steps.append(("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cats))
    model = Pipeline([("prep", ColumnTransformer(steps)),
        ("rf", RandomForestRegressor(n_estimators=200, min_samples_leaf=5,
                                     max_features=0.8, random_state=42, n_jobs=-1))])
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    base = np.full(len(yte), ytr.median())
    base_mae = mean_absolute_error(yte, base)
    rf_mae = mean_absolute_error(yte, pred)
    result = {"experiment": "LaDe last-mile delivery duration pilot",
      "dataset_file": input_path.name, "split": "chronological 80/20 by accept_time",
      "data_audit": audit, "metrics": {
        "train_rows": int(len(Xtr)), "test_rows": int(len(Xte)),
        "median_baseline_mae_minutes": float(base_mae),
        "random_forest_mae_minutes": float(rf_mae),
        "random_forest_rmse_minutes": float(mean_squared_error(yte,pred)**0.5),
        "random_forest_r2": float(r2_score(yte,pred)),
        "mae_improvement_over_baseline_pct": float((base_mae-rf_mae)/base_mae*100)},
      "limitations": ["Last-mile courier delivery is not warehouse dispatch.",
        "Courier/order identifiers and post-acceptance GPS/outcome fields are excluded.",
        "Single-city pilot does not establish cross-city generalisation.",
        "Exploratory results only; verify timestamp semantics and dataset terms."]}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--output", type=Path, default=Path("reports/lade_last_mile_pilot.json"))
    a=p.parse_args()
    run(a.input, a.output)
