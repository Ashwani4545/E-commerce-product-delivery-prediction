import pandas as pd

from pipelines.train_operational import (
    CATEGORICAL_FEATURES, NUMERIC_FEATURES, TARGET,
    load_table, make_pipeline,
)
from sklearn.ensemble import HistGradientBoostingClassifier


def test_operational_training_table_requires_complete_binary_target(tmp_path):
    row = {
        "order_id": "o1",
        "order_placed_at": "2025-01-01T09:00:00+00:00",
        TARGET: 0,
    }
    for column in NUMERIC_FEATURES:
        row[column] = 1.0
    for column in CATEGORICAL_FEATURES:
        row[column] = "known"
    rows = []
    for i in range(20):
        item = dict(row)
        item["order_id"] = f"o{i}"
        item["order_placed_at"] = (pd.Timestamp("2025-01-01", tz="UTC") + pd.Timedelta(days=i)).isoformat()
        item[TARGET] = i % 2
        rows.append(item)
    path = tmp_path / "operational.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    frame = load_table(path)
    assert len(frame) == 20
    assert set(frame[TARGET]) == {0, 1}


def test_hist_gradient_boosting_pipeline_fits_operational_features(tmp_path):
    row = {
        "order_id": "o1",
        "order_placed_at": "2025-01-01T09:00:00+00:00",
        TARGET: 0,
    }
    for column in NUMERIC_FEATURES:
        row[column] = 1.0
    for column in CATEGORICAL_FEATURES:
        row[column] = "known"
    frame = pd.DataFrame([{**row, "order_id": f"o{i}", TARGET: i % 2} for i in range(30)])
    model = make_pipeline(HistGradientBoostingClassifier(max_iter=5, random_state=42))
    features = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    model.fit(frame[features], frame[TARGET])
    assert len(model.predict_proba(frame[features])) == 30
