"""Leakage-aware evaluation for a provisional order-to-shipping SLA target.

The business meaning of shipping_date must be explicitly confirmed before a
model artifact can be saved. Only order-time fields are used as model inputs.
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


def prepare_training_data(path: Path, sla_days: int = 5):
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
    y = (elapsed_days > sla_days).astype("int8")
    if "delivery_delayed" in df.columns:
        supplied = pd.to_numeric(df.delivery_delayed, errors="coerce")
        if supplied.isna().any() or not supplied.isin([0, 1]).all():
            raise ValueError("delivery_delayed must contain only 0/1 values.")
        if not supplied.astype(int).equals(y.astype(int)):
            raise ValueError("delivery_delayed conflicts with shipping_date - order_date > SLA.")
    if y.nunique() != 2:
        raise ValueError("The dataset must contain both on-time and delayed records.")

    X = pd.DataFrame(index=df.index)
    X["price"] = df.price
    X["quantity"] = df.quantity
    X["order_value"] = df.price * df.quantity
    X["order_dayofweek"] = df.order_date.dt.dayofweek
    X["order_month"] = df.order_date.dt.month
    for col in CATEGORICAL_FEATURES:
        X[col] = df[col].astype(str)
    # Preserve chronological row order for a realistic future-period holdout.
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
    parser.add_argument("--output", default="models/delivery_delay_model.joblib")
    parser.add_argument("--report", default="reports/model_evaluation.json")
    parser.add_argument("--sla-days", type=int, default=5)
    parser.add_argument(
        "--shipping-date-meaning",
        choices=("unconfirmed", "dispatch", "delivery"),
        default="unconfirmed",
        help=("Confirm with the source-data owner whether shipping_date is dispatch "
              "or actual customer delivery. The default blocks model artifact creation.")
    )
    args = parser.parse_args()

    if args.shipping_date_meaning == "delivery":
        source = read_dataset(Path(args.data))
        if "delivery_status" in source.columns:
            statuses = source["delivery_status"].astype("string").str.strip().str.lower()
            if (statuses != "delivered").any():
                raise ValueError(
                    "The delivery target requires completed-delivery records only. "
                    "This dataset contains non-Delivered statuses; resolve completion, "
                    "return, cancellation, and partial-shipment policy first."
                )

    X, y = prepare_training_data(Path(args.data), args.sla_days)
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
        pred = model.predict(X_test)
        proba = model.predict_proba(X_test)[:, 1]
        results[name] = evaluate(y_test, pred, proba)
        fitted[name] = model

    baseline_auc = results["majority_baseline"]["roc_auc"]
    eligible = [
        name for name in candidates if name != "majority_baseline"
        and results[name]["roc_auc"] >= 0.55
        and results[name]["roc_auc"] > baseline_auc + 0.02
    ]
    best_candidate = max(eligible, key=lambda name: results[name]["roc_auc"]) if eligible else None
    # A strong metric cannot resolve an ambiguous label. Require explicit source-owner
    # confirmation before allowing an artifact to be written.
    best_name = best_candidate if args.shipping_date_meaning != "unconfirmed" else None
    target_name = {
        "unconfirmed": "order-to-shipping interval SLA breach (business meaning unconfirmed)",
        "dispatch": "order-to-dispatch SLA breach",
        "delivery": "order-to-customer-delivery SLA breach",
    }[args.shipping_date_meaning]
    report = {
        "dataset": str(Path(args.data)),
        "rows_used": int(len(X)),
        "features": NUMERIC_FEATURES + CATEGORICAL_FEATURES,
        "excluded_columns": [
            "shipping_date", "delivery_days", "delivery_status", "delivery_delayed",
            "order_id", "customer_id", "product_id", "shipping_address", "billing_address"
        ],
        "shipping_date_meaning": args.shipping_date_meaning,
        "target_definition": f"{target_name}; elapsed whole days > {args.sla_days}",
        "sla_definition": f"breached when elapsed whole days > {args.sla_days}",
        "class_counts": {str(int(k)): int(v) for k, v in y.value_counts().sort_index().items()},
        "split": {"method": "chronological", "train_fraction": 0.8, "shuffle": False},
        "metrics": results,
        "candidate_model": best_candidate,
        "selected_model": best_name,
        "deployment_decision": (
            "model_saved" if best_name else
            "target_semantics_unconfirmed" if args.shipping_date_meaning == "unconfirmed" else
            "no_model_signal_detected"
        ),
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
        if args.shipping_date_meaning == "unconfirmed":
            print("No model artifact saved: confirm whether shipping_date means dispatch or customer delivery.")
        else:
            print("No deployable model saved: candidate models did not show sufficient ROC-AUC lift.")
    print(json.dumps(report, indent=2))
    if best_name is None:
        print("\nConclusion: no model artifact is approved. Confirm target semantics and obtain representative operational data before deployment.")


if __name__ == "__main__":
    main()
