"""Leakage-aware training for predicting order-to-dispatch lead time.

The label is 1 when more than five whole days elapse between order placement
and warehouse dispatch. It is not a customer-delivery lateness label.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = ["price", "quantity", "order_value", "order_dayofweek", "order_month"]
CATEGORICAL_FEATURES = ["category", "customer_segment", "channel", "device_type"]
REQUIRED_COLUMNS = ["order_date", "shipping_date", "price", "quantity", *CATEGORICAL_FEATURES]


def read_dataset(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError("Supported dataset formats are .csv, .xlsx and .xls")


def prepare_training_data(path: Path, threshold_days: int = 5):
    """Build the dispatch-over-threshold target from order and dispatch dates."""
    if threshold_days < 0:
        raise ValueError("threshold_days must be zero or greater.")
    df = read_dataset(path).copy()
    missing = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["shipping_date"] = pd.to_datetime(df["shipping_date"], errors="coerce")
    for col in ("price", "quantity"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=REQUIRED_COLUMNS).copy()
    df = df[df.shipping_date >= df.order_date].copy()
    if df.empty:
        raise ValueError("No valid records remain after validating dates and numeric fields.")

    elapsed_days = (df.shipping_date - df.order_date).dt.days
    y = (elapsed_days > threshold_days).astype("int8")
    y.name = "dispatch_over_5_days"

    # Legacy workbook names are checked as arithmetic aliases only.
    if "delivery_days" in df.columns:
        supplied_days = pd.to_numeric(df.delivery_days, errors="coerce")
        if supplied_days.isna().any() or not supplied_days.astype(int).equals(elapsed_days.astype(int)):
            raise ValueError("Legacy delivery_days does not match order-to-dispatch elapsed days.")
    if "delivery_delayed" in df.columns:
        supplied = pd.to_numeric(df.delivery_delayed, errors="coerce")
        if supplied.isna().any() or not supplied.isin([0, 1]).all():
            raise ValueError("Legacy delivery_delayed must contain only 0/1 values.")
        if not supplied.astype(int).equals(y.astype(int)):
            raise ValueError("Legacy delivery_delayed conflicts with the dispatch-over-5-days target.")
    if y.nunique() != 2:
        raise ValueError("The dataset must contain both within-threshold and over-threshold records.")

    X = pd.DataFrame(index=df.index)
    X["price"] = df.price
    X["quantity"] = df.quantity
    X["order_value"] = df.price * df.quantity
    X["order_dayofweek"] = df.order_date.dt.dayofweek
    X["order_month"] = df.order_date.dt.month
    for col in CATEGORICAL_FEATURES:
        X[col] = df[col].astype(str)
    X = X.loc[df.sort_values("order_date", kind="stable").index]
    y = y.loc[X.index]
    return X, y


def build_pipeline(classifier=None):
    if classifier is None:
        classifier = RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced",
            random_state=42, n_jobs=-1
        )
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    preprocess = ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
    return Pipeline([("preprocessor", preprocess), ("classifier", classifier)])


def evaluate(y_true, pred, proba):
    return {
        "accuracy": round(float(accuracy_score(y_true, pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, pred)), 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, proba)), 4),
        "confusion_matrix": confusion_matrix(y_true, pred).tolist(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/ecommerce_orders_processed.xlsx")
    parser.add_argument("--output", default="models/dispatch_over_5_days_model.joblib")
    parser.add_argument("--report", default="reports/model_evaluation.json")
    parser.add_argument("--threshold-days", "--sla-days", dest="threshold_days",
                        type=int, default=5,
                        help="Flag orders taking more than this many whole days to dispatch.")
    args = parser.parse_args()

    X, y = prepare_training_data(Path(args.data), args.threshold_days)
    split_at = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_at], X.iloc[split_at:]
    y_train, y_test = y.iloc[:split_at], y.iloc[split_at:]
    if y_train.nunique() < 2 or y_test.nunique() < 2:
        raise ValueError("Chronological train and test periods must each contain both classes.")

    candidates = {
        "majority_baseline": DummyClassifier(strategy="most_frequent"),
        "logistic_regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced",
            random_state=42, n_jobs=-1
        ),
        "extra_trees": ExtraTreesClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced",
            random_state=42, n_jobs=-1
        ),
    }
    results, fitted = {}, {}
    for name, classifier in candidates.items():
        model = build_pipeline(classifier)
        model.fit(X_train, y_train)
        results[name] = evaluate(
            y_test, model.predict(X_test), model.predict_proba(X_test)[:, 1]
        )
        fitted[name] = model

    baseline_auc = results["majority_baseline"]["roc_auc"]
    eligible = [
        name for name in candidates if name != "majority_baseline"
        and results[name]["roc_auc"] >= 0.55
        and results[name]["roc_auc"] > baseline_auc + 0.02
    ]
    best_name = max(eligible, key=lambda name: results[name]["roc_auc"]) if eligible else None
    report = {
        "dataset": str(Path(args.data)),
        "rows_used": int(len(X)),
        "target_name": "dispatch_over_5_days",
        "target_definition": (
            f"1 when whole calendar-day difference (shipping_date - order_date) "
            f"> {args.threshold_days}; shipping_date is the warehouse dispatch date"
        ),
        "business_interpretation": "order-to-dispatch lead time only; not customer delivery lateness",
        "threshold_days": args.threshold_days,
        "features": NUMERIC_FEATURES + CATEGORICAL_FEATURES,
        "excluded_columns": [
            "shipping_date", "delivery_days", "delivery_status", "delivery_delayed",
            "order_id", "customer_id", "product_id", "shipping_address", "billing_address"
        ],
        "class_counts": {
            "within_threshold": int((y == 0).sum()),
            "over_threshold": int((y == 1).sum()),
        },
        "split": {"method": "chronological", "train_fraction": 0.8, "shuffle": False},
        "metrics": results,
        "selected_model": best_name,
        "deployment_decision": "model_saved" if best_name else "no_predictive_signal_detected",
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    output = Path(args.output)
    if best_name:
        output.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(fitted[best_name], output)
        print(f"Saved {best_name} to {output}")
    else:
        if output.exists():
            output.unlink()
        print("No deployable model saved: checkout-time features do not meet the evaluation gate.")
    print(json.dumps(report, indent=2))
    if best_name is None:
        print("\nConclusion: the current dataset does not support reliable prediction of dispatch taking more than the configured threshold.")


if __name__ == "__main__":
    main()
