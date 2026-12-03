"""Train and save the delivery-delay classification pipeline."""
import argparse
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = ["price", "quantity", "order_value", "order_dayofweek", "order_month"]
CATEGORICAL_FEATURES = ["category", "customer_segment", "channel", "device_type"]
REQUIRED_COLUMNS = ["order_date", "shipping_date", "price", "quantity", "category", "customer_segment", "channel", "device_type"]


def prepare_training_data(csv_path: Path, sla_days: int = 5):
    if not csv_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {csv_path}. Pass a valid CSV path using --data.")
    df = pd.read_csv(csv_path)
    missing = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["shipping_date"] = pd.to_datetime(df["shipping_date"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df = df.dropna(subset=["order_date", "shipping_date", "price", "quantity"])
    df = df[df["shipping_date"] >= df["order_date"]]
    if df.empty:
        raise ValueError("No valid rows remain after validating dates and numeric fields.")
    days = (df["shipping_date"] - df["order_date"]).dt.days
    y = (days > sla_days).astype(int)
    if y.nunique() < 2:
        raise ValueError("Training data must contain both on-time and delayed examples.")
    X = pd.DataFrame(index=df.index)
    X["price"] = df["price"]
    X["quantity"] = df["quantity"]
    X["order_value"] = df["price"] * df["quantity"]
    X["order_dayofweek"] = df["order_date"].dt.dayofweek
    X["order_month"] = df["order_date"].dt.month
    for column in CATEGORICAL_FEATURES:
        X[column] = df[column].fillna("Unknown").astype(str)
    return X, y


def build_pipeline():
    numeric = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
    categorical = Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))])
    preprocessing = ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
    return Pipeline([
        ("preprocessor", preprocessing),
        ("classifier", RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1)),
    ])


def main():
    parser = argparse.ArgumentParser(description="Train the e-commerce delivery-delay model.")
    parser.add_argument("--data", default="data/ecommerce_orders_clean.csv")
    parser.add_argument("--output", default="models/delivery_delay_model.joblib")
    parser.add_argument("--sla-days", type=int, default=5)
    args = parser.parse_args()
    X, y = prepare_training_data(Path(args.data), args.sla_days)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)
    predictions = pipeline.predict(X_test)
    print(f"Rows used: {len(X)}")
    print(f"Delayed rate: {y.mean():.3f}")
    print(f"F1 score: {f1_score(y_test, predictions):.4f}")
    print("Confusion matrix:\n", confusion_matrix(y_test, predictions))
    print(classification_report(y_test, predictions, zero_division=0))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, output)
    print(f"Saved trained model to: {output.resolve()}")


if __name__ == "__main__":
    main()
