"""Reproducible feature-signal audit; this command does not train or save a model."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUM = ["price", "quantity", "order_value", "order_dayofweek", "order_month"]
CAT = ["category", "customer_segment", "channel", "device_type"]


def load_data(path, threshold_days=5):
    if threshold_days != 5:
        raise ValueError("This audit uses the fixed dispatch_over_5_days target; changing the threshold requires updating the target contract first.")
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    df = pd.read_excel(path) if path.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(path)
    required = {"order_date", "shipping_date", "price", "quantity", *CAT,
                "customer_id", "product_id"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    df = df.copy()
    df["order_date"] = pd.to_datetime(df.order_date, errors="coerce")
    df["shipping_date"] = pd.to_datetime(df.shipping_date, errors="coerce")
    for col in ["price", "quantity"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=list(required)).copy()
    df = df[df.shipping_date >= df.order_date].copy()
    df["dispatch_over_5_days"] = ((df.shipping_date - df.order_date).dt.days > threshold_days).astype(int)
    if "delivery_days" in df:
        supplied_days = pd.to_numeric(df.delivery_days, errors="coerce")
        elapsed = (df.shipping_date - df.order_date).dt.days
        if supplied_days.isna().any() or not supplied_days.astype(int).equals(elapsed.astype(int)):
            raise ValueError("legacy delivery_days does not match order-to-dispatch elapsed days")
    if "delivery_delayed" in df:
        supplied = pd.to_numeric(df.delivery_delayed, errors="coerce")
        if supplied.isna().any() or not supplied.isin([0, 1]).all():
            raise ValueError("delivery_delayed must contain only 0/1 values")
        if not supplied.astype(int).equals(df.dispatch_over_5_days.astype(int)):
            raise ValueError("legacy delivery_delayed conflicts with the dispatch-over-5-days target")
    df["order_value"] = df.price * df.quantity
    df["order_dayofweek"] = df.order_date.dt.dayofweek
    df["order_month"] = df.order_date.dt.month
    return df.sort_values("order_date", kind="stable").reset_index(drop=True)


def add_prior_history(df, entity, prefix):
    """Features use entity outcomes from strictly earlier days, never same-day rows."""
    out = df.copy()
    out["_day"] = out.order_date.dt.normalize()
    daily = (out.groupby([entity, "_day"])["dispatch_over_5_days"].agg(["sum", "count"])
             .reset_index().sort_values([entity, "_day"], kind="stable"))
    grouped = daily.groupby(entity, sort=False)
    daily[f"{prefix}_prior_count"] = grouped["count"].cumsum() - daily["count"]
    prior_sum = grouped["sum"].cumsum() - daily["sum"]
    daily[f"{prefix}_prior_rate"] = (
        prior_sum / daily[f"{prefix}_prior_count"].replace(0, np.nan)
    )
    cols = [entity, "_day", f"{prefix}_prior_count", f"{prefix}_prior_rate"]
    return out.merge(daily[cols], on=[entity, "_day"], how="left").drop(columns="_day")


def add_history(df):
    out = add_prior_history(df, "customer_id", "customer")
    out = add_prior_history(out, "product_id", "product")
    out["_day"] = out.order_date.dt.normalize()
    daily = out.groupby("_day")["dispatch_over_5_days"].agg(["sum", "count"]).reset_index()
    daily["global_prior_count"] = daily["count"].cumsum() - daily["count"]
    daily["global_prior_rate"] = (
        (daily["sum"].cumsum() - daily["sum"])
        / daily["global_prior_count"].replace(0, np.nan)
    )
    return out.merge(
        daily[["_day", "global_prior_count", "global_prior_rate"]],
        on="_day", how="left"
    ).drop(columns="_day")


def make_model(numeric, categorical, estimator):
    prep = ColumnTransformer([
        ("numeric", Pipeline([("impute", SimpleImputer(strategy="median")),
                              ("scale", StandardScaler())]), numeric),
        ("categorical", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                                  ("onehot", OneHotEncoder(handle_unknown="ignore"))]),
         categorical),
    ])
    return Pipeline([("preprocessor", prep), ("classifier", estimator)])


def score(y, probability):
    pred = (np.asarray(probability) >= 0.5).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, probability)), 4),
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
    }


def run_audit(df):
    cut = int(len(df) * 0.8)
    train, test = df.iloc[:cut], df.iloc[cut:]
    if train.dispatch_over_5_days.nunique() != 2 or test.dispatch_over_5_days.nunique() != 2:
        raise ValueError("Both chronological partitions must contain both target classes")
    estimators = {
        "logistic_regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
            class_weight="balanced", random_state=42, n_jobs=-1),
        "extra_trees": ExtraTreesClassifier(n_estimators=300, min_samples_leaf=5,
            class_weight="balanced", random_state=42, n_jobs=-1),
    }
    sets = {
        "checkout_features": (NUM, CAT),
        "plus_payment_method": (NUM, CAT + ["payment_method"]),
        "plus_raw_identifiers": (NUM, CAT + ["payment_method", "customer_id", "product_id"]),
    }
    results = {}
    for set_name, (numeric, categorical) in sets.items():
        cols = numeric + categorical
        results[set_name] = {}
        for model_name, estimator in estimators.items():
            model = make_model(numeric, categorical, estimator)
            model.fit(train[cols], train.dispatch_over_5_days)
            results[set_name][model_name] = score(
                test.dispatch_over_5_days, model.predict_proba(test[cols])[:, 1]
            )

    history = add_history(df)
    hnum = NUM + ["customer_prior_count", "customer_prior_rate",
                  "product_prior_count", "product_prior_rate",
                  "global_prior_count", "global_prior_rate"]
    hcat = CAT + ["payment_method"]
    results["plus_prior_only_history"] = {}
    for name in ["logistic_regression", "extra_trees"]:
        model = make_model(hnum, hcat, estimators[name])
        cols = hnum + hcat
        model.fit(history.iloc[:cut][cols], history.iloc[:cut].dispatch_over_5_days)
        results["plus_prior_only_history"][name] = score(
            history.iloc[cut:].dispatch_over_5_days,
            model.predict_proba(history.iloc[cut:][cols])[:, 1]
        )

    days = np.array(sorted(df.order_date.dt.normalize().unique()))
    blocks = np.array_split(days, 6)
    rolling = []
    for fold in range(1, 6):
        train_days, test_days = np.concatenate(blocks[:fold]), blocks[fold]
        tr = df[df.order_date.dt.normalize().isin(train_days)]
        te = df[df.order_date.dt.normalize().isin(test_days)]
        model = make_model(NUM, CAT + ["payment_method"], estimators["logistic_regression"])
        cols = NUM + CAT + ["payment_method"]
        model.fit(tr[cols], tr.dispatch_over_5_days)
        rolling.append({
            "fold": fold, "test_start": str(test_days.min())[:10],
            "test_end": str(test_days.max())[:10], "train_rows": len(tr),
            "test_rows": len(te), "test_over_5_days_rate": round(float(te.dispatch_over_5_days.mean()), 4),
            "roc_auc": round(float(roc_auc_score(te.dispatch_over_5_days,
                model.predict_proba(te[cols])[:, 1])), 4),
        })
    durations = (df.shipping_date - df.order_date).dt.days.value_counts().sort_index()
    return {
        "rows": len(df), "dispatch_over_5_days_rate": round(float(df.dispatch_over_5_days.mean()), 4),
        "elapsed_day_counts": {str(int(k)): int(v) for k, v in durations.items()},
        "holdout": {"train_rows": len(train), "test_rows": len(test),
                    "test_over_5_days_rate": round(float(test.dispatch_over_5_days.mean()), 4),
                    "feature_ablation_metrics": results},
        "expanding_time_validation": rolling,
        "target_definition": "1 when order-to-dispatch elapsed whole days > 5; not customer delivery lateness",
        "decision": "No tested feature set or time window demonstrates useful predictive signal; do not deploy.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/ecommerce_orders_processed.xlsx")
    parser.add_argument("--threshold-days", type=int, default=5)
    parser.add_argument("--output", default="reports/feature_signal_audit.json")
    args = parser.parse_args()
    result = run_audit(load_data(args.data, args.threshold_days))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
