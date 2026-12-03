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
from sklearn.ensemble import (ExtraTreesClassifier, GradientBoostingClassifier,
                              HistGradientBoostingClassifier, RandomForestClassifier)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score,
                             balanced_accuracy_score, brier_score_loss,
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
    if threshold_days != 5:
        raise ValueError("The current target contract is fixed at five days; update target naming and downstream API contracts before changing it.")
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
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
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
        "average_precision": round(float(average_precision_score(y_true, proba)), 4),
        "brier_score": round(float(brier_score_loss(y_true, proba)), 4),
        "confusion_matrix": confusion_matrix(y_true, pred).tolist(),
    }


def validate_external_period(training_raw: pd.DataFrame, external_raw: pd.DataFrame) -> None:
    """Require a later, independently keyed export when order IDs are available."""
    if "order_date" not in external_raw.columns:
        raise ValueError("External validation data must contain order_date.")
    train_dates = pd.to_datetime(training_raw["order_date"], errors="coerce")
    external_dates = pd.to_datetime(external_raw["order_date"], errors="coerce")
    train_max_date = train_dates.max()
    external_min_date = external_dates.min()
    if pd.isna(train_max_date) or pd.isna(external_min_date) or external_min_date <= train_max_date:
        raise ValueError("External validation must be a strictly later, non-overlapping time period.")

    train_has_ids = "order_id" in training_raw.columns
    external_has_ids = "order_id" in external_raw.columns
    if train_has_ids != external_has_ids:
        raise ValueError("Both training and external validation exports must include order_id to verify independence.")
    if train_has_ids:
        train_ids = training_raw["order_id"].astype("string").str.strip()
        external_ids = external_raw["order_id"].astype("string").str.strip()
        if train_ids.isna().any() or train_ids.eq("").any() or train_ids.duplicated().any():
            raise ValueError("Training order_id values must be present and unique.")
        if external_ids.isna().any() or external_ids.eq("").any() or external_ids.duplicated().any():
            raise ValueError("External validation order_id values must be present and unique.")
        overlap = set(train_ids) & set(external_ids)
        if overlap:
            raise ValueError("Training and external validation order IDs must not overlap.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/ecommerce_orders_processed.xlsx")
    parser.add_argument("--output", default="models/dispatch_over_5_days_model.joblib")
    parser.add_argument("--report", default="reports/model_evaluation.json")
    parser.add_argument(
        "--external-validation-data", type=Path, default=None,
        help="Independent, later-period labelled dataset. Required before any model artifact can be saved."
    )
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
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=150, learning_rate=0.05, max_depth=2,
            min_samples_leaf=10, random_state=42
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=150, learning_rate=0.05, max_leaf_nodes=15,
            l2_regularization=1.0, random_state=42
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
    candidate_name = max(eligible, key=lambda name: results[name]["roc_auc"]) if eligible else None

    external_metrics = None
    external_baseline = None
    external_pass = False
    if args.external_validation_data is not None and candidate_name is not None:
        external_raw = read_dataset(args.external_validation_data)
        training_raw = read_dataset(Path(args.data))
        validate_external_period(training_raw, external_raw)
        X_external, y_external = prepare_training_data(args.external_validation_data, args.threshold_days)
        if y_external.nunique() < 2:
            raise ValueError("External validation data must contain both target classes.")
        external_model = fitted[candidate_name]
        external_metrics = evaluate(
            y_external, external_model.predict(X_external),
            external_model.predict_proba(X_external)[:, 1]
        )
        prior_baseline = DummyClassifier(strategy="prior")
        prior_baseline.fit(X_train, y_train)
        external_baseline = evaluate(
            y_external, prior_baseline.predict(X_external),
            prior_baseline.predict_proba(X_external)[:, 1]
        )
        external_pass = (
            external_metrics["roc_auc"] >= 0.55
            and external_metrics["roc_auc"] > external_baseline["roc_auc"] + 0.02
            and external_metrics["average_precision"] > external_baseline["average_precision"] + 0.02
        )

    deployment_pass = bool(candidate_name and external_pass)
    best_name = candidate_name if deployment_pass else None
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
        "candidate_model": candidate_name,
        "selected_model": best_name,
        "external_validation": {
            "provided": args.external_validation_data is not None,
            "metrics": external_metrics,
            "baseline_metrics": external_baseline,
            "passed": external_pass,
            "required_for_artifact": True,
        },
        "deployment_decision": (
            "model_saved_after_external_validation" if deployment_pass
            else "external_validation_required" if candidate_name and args.external_validation_data is None
            else "external_validation_failed" if candidate_name and args.external_validation_data is not None
            else "no_predictive_signal_detected"
        ),
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    output = Path(args.output)
    if best_name:
        final_model = build_pipeline(candidates[best_name])
        final_model.fit(X, y)
        output.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(final_model, output)
        print(f"Saved {best_name} after independent future-period validation to {output}")
    else:
        if output.exists():
            output.unlink()
        print("No deployable model saved: internal signal and independent future-period validation are both required.")
    print(json.dumps(report, indent=2))
    if best_name is None:
        print("\nConclusion: the current dataset does not support reliable prediction of dispatch taking more than the configured threshold.")


if __name__ == "__main__":
    main()
