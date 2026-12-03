from pathlib import Path

import pandas as pd

from pipelines.train import build_pipeline, prepare_training_data

def test_training_pipeline_can_fit_small_sample(tmp_path):
    rows = []
    for index in range(30):
        order_date = pd.Timestamp("2025-01-01") + pd.Timedelta(days=index)
        delay_days = 7 if index % 2 else 2
        rows.append({
            "order_date": order_date,
            "shipping_date": order_date + pd.Timedelta(days=delay_days),
            "price": 20 + index,
            "quantity": 1 + index % 3,
            "category": "Electronics" if index % 2 else "Home",
            "customer_segment": "Regular",
            "channel": "Direct",
            "device_type": "Mobile",
        })
    csv_path = tmp_path / "sample_orders.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    X, y = prepare_training_data(csv_path)
    assert len(X) == 30
    assert set(y.unique()) == {0, 1}
    pipeline = build_pipeline()
    pipeline.fit(X, y)
    assert pipeline.predict(X.iloc[:2]).shape == (2,)
