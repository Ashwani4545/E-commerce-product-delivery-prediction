"""Train an operational dispatch model from leakage-safe event-built tables.

Both an internal chronological holdout and a separate, strictly later external
validation export must pass before an artifact is saved.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    ExtraTreesClassifier, GradientBoostingClassifier,
    HistGradientBoostingClassifier, RandomForestClassifier,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss,
    precision_score, recall_score, roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = [
    "package_weight_kg", "package_length_cm", "package_width_cm",
    "package_height_cm", "order_dayofweek", "order_month", "backlog_count",
    "capacity_indicator", "recent_dispatched_orders",
    "recent_over_5_day_dispatch_rate", "warehouse_prior_dispatch_count",
    "warehouse_prior_over_5_day_rate", "carrier_prior_dispatch_count",
    "carrier_prior_over_5_day_rate",
]
CATEGORICAL_FEATURES = [
    "destination_region", "warehouse_id", "carrier_id", "service_level",
    "inventory_status_at_order", "carrier_route_id",
]
TARGET = "dispatch_over_5_days"
REQUIRED = ["order_id", "order_placed_at", TARGET, *NUMERIC_FEATURES, *CATEGORICAL_FEATURES]


def load_table(path: Path):
    if not path.is_file():
        raise FileNotFoundError(path)
    frame = pd.read_csv(path)
    missing = sorted(set(REQUIRED) - set(frame.columns))
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")
    frame = frame.copy()
    frame["order_placed_at"] = pd.to_datetime(frame["order_placed_at"], utc=True, errors="coerce")
    if frame.order_placed_at.isna().any():
        raise ValueError("order_placed_at must contain valid timezone-aware timestamps.")
    if frame.order_id.isna().any() or frame.order_id.duplicated().any():
        raise ValueError("order_id must be present and unique.")
    target = pd.to_numeric(frame[TARGET], errors="coerce")
    if target.isna().any() or not target.isin([0, 1]).all() or target.nunique() != 2:
        raise ValueError(f"{TARGET} must contain both binary classes.")
    frame[TARGET] = target.astype("int8")
    for column in NUMERIC_FEATURES:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    for column in CATEGORICAL_FEATURES:
        frame[column] = frame[column].fillna("unknown").astype(str)
    return frame.sort_values("order_placed_at", kind="stable").reset_index(drop=True)


def make_pipeline(classifier):
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    prep = ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
    return Pipeline([("preprocessor", prep), ("classifier", classifier)])


def score(y, pred, probability):
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision_at_0_5": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall_at_0_5": round(float(recall_score(y, pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y, probability)), 4),
        "average_precision": round(float(average_precision_score(y, probability)), 4),
        "brier_score": round(float(brier_score_loss(y, probability)), 4),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-data", type=Path, required=True)
    parser.add_argument("--external-validation-data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("models/operational_dispatch_model.joblib"))
    parser.add_argument("--report", type=Path, default=Path("reports/operational_model_evaluation.json"))
    args = parser.parse_args()

    train = load_table(args.training_data)
    future = load_table(args.external_validation_data)
    if future.order_placed_at.min() <= train.order_placed_at.max():
        raise ValueError("External validation data must be a strictly later, non-overlapping time period.")
    if set(train.order_id) & set(future.order_id):
        raise ValueError("Training and external validation order IDs must not overlap.")
    split = int(len(train) * 0.8)
    if split < 2:
        raise ValueError("Not enough rows for a chronological 80/20 split.")
    fit, holdout = train.iloc[:split], train.iloc[split:]
    if fit[TARGET].nunique() < 2 or holdout[TARGET].nunique() < 2:
        raise ValueError("Training and holdout periods must each contain both classes.")

    features = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    X_fit, y_fit = fit[features], fit[TARGET]
    X_holdout, y_holdout = holdout[features], holdout[TARGET]
    X_future, y_future = future[features], future[TARGET]
    candidates = {
        "majority_prior_baseline": DummyClassifier(strategy="prior"),
        "logistic_regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(
            n_estimators=400, min_samples_leaf=5, class_weight="balanced",
            random_state=42, n_jobs=-1
        ),
        "extra_trees": ExtraTreesClassifier(
            n_estimators=400, min_samples_leaf=5, class_weight="balanced",
            random_state=42, n_jobs=-1
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=200, learning_rate=0.05, max_depth=2,
            min_samples_leaf=10, random_state=42
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
            l2_regularization=1.0, random_state=42
        ),
    }
    models, internal = {}, {}
    for name, classifier in candidates.items():
        pipeline = make_pipeline(classifier)
        pipeline.fit(X_fit, y_fit)
        models[name] = pipeline
        internal[name] = score(
            y_holdout, pipeline.predict(X_holdout),
            pipeline.predict_proba(X_holdout)[:, 1]
        )

    baseline = internal["majority_prior_baseline"]
    eligible = [
        name for name in candidates if name != "majority_prior_baseline"
        and internal[name]["roc_auc"] >= 0.55
        and internal[name]["roc_auc"] > baseline["roc_auc"] + 0.02
        and internal[name]["average_precision"] > baseline["average_precision"] + 0.02
    ]
    candidate = max(eligible, key=lambda name: internal[name]["roc_auc"]) if eligible else None
    external = None
    external_baseline = None
    passed = False
    if candidate:
        selected = models[candidate]
        external = score(
            y_future, selected.predict(X_future),
            selected.predict_proba(X_future)[:, 1]
        )
        prior = DummyClassifier(strategy="prior").fit(X_fit, y_fit)
        external_baseline = score(
            y_future, prior.predict(X_future), prior.predict_proba(X_future)[:, 1]
        )
        passed = (
            external["roc_auc"] >= 0.55
            and external["roc_auc"] > external_baseline["roc_auc"] + 0.02
            and external["average_precision"] > external_baseline["average_precision"] + 0.02
        )

    report = {
        "target": TARGET,
        "target_definition": "order-to-warehouse-dispatch whole days greater than five (or business-approved threshold in source build)",
        "training_rows": int(len(train)),
        "internal_holdout_rows": int(len(holdout)),
        "independent_future_rows": int(len(future)),
        "features": features,
        "internal_metrics": internal,
        "candidate_model": candidate,
        "external_metrics": external,
        "external_baseline_metrics": external_baseline,
        "external_validation_passed": passed,
        "deployment_decision": "artifact_saved" if passed else "do_not_deploy",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if passed and candidate:
        final_model = make_pipeline(candidates[candidate])
        final_model.fit(train[features], train[TARGET])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(final_model, args.output)
        print(f"Saved validated operational model: {args.output}")
    else:
        if args.output.exists():
            args.output.unlink()
        print("No operational model saved: internal and independent future validation gates did not both pass.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
