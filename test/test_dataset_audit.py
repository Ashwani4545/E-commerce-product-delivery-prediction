import pandas as pd
import pytest

from pipelines.train import prepare_training_data


def sample_orders():
    rows = []
    for index in range(20):
        order_date = pd.Timestamp("2025-01-01") + pd.Timedelta(days=index)
        elapsed = 7 if index % 2 else 2
        rows.append({
            "order_date": order_date,
            "shipping_date": order_date + pd.Timedelta(days=elapsed),
            "price": 15.0 + index,
            "quantity": 1 + index % 2,
            "category": "Books" if index % 2 else "Home",
            "customer_segment": "VIP",
            "channel": "Email",
            "device_type": "Mobile",
            "delivery_days": elapsed,
            "delivery_delayed": int(elapsed > 5),
        })
    return pd.DataFrame(rows)


def test_excel_input_and_post_outcome_feature_exclusion(tmp_path):
    path = tmp_path / "orders.xlsx"
    sample_orders().to_excel(path, index=False)
    X, y = prepare_training_data(path)
    assert len(X) == 20
    assert set(y.unique()) == {0, 1}
    assert set(X.columns) == {
        "price", "quantity", "order_value", "order_dayofweek", "order_month",
        "category", "customer_segment", "channel", "device_type",
    }
    assert "shipping_date" not in X.columns
    assert "delivery_days" not in X.columns
    assert "delivery_delayed" not in X.columns


def test_conflicting_existing_target_is_rejected(tmp_path):
    path = tmp_path / "bad.csv"
    frame = sample_orders()
    frame.loc[0, "delivery_delayed"] = 1
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="conflicts"):
        prepare_training_data(path)


def test_sla_boundary_and_chronological_order_are_preserved(tmp_path):
    frame = sample_orders().iloc[::-1].reset_index(drop=True)
    frame.loc[0, "shipping_date"] = frame.loc[0, "order_date"] + pd.Timedelta(days=6)
    frame.loc[1, "shipping_date"] = frame.loc[1, "order_date"] + pd.Timedelta(days=5)
    frame.loc[0, "delivery_delayed"] = 1
    frame.loc[1, "delivery_delayed"] = 0
    path = tmp_path / "reverse_orders.csv"
    frame.to_csv(path, index=False)

    X, y = prepare_training_data(path, sla_days=5)

    assert X.index.tolist() == sorted(X.index.tolist(), reverse=True)
    assert y.loc[19] == 1
    assert y.loc[18] == 0
