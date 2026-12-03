import pandas as pd
import pytest

from analysis.validate_operational_data import validate_operational_data


def write_inputs(tmp_path, event_time="2025-01-02T09:00:00+00:00"):
    orders = pd.DataFrame([{
        "order_id": "o-1",
        "order_placed_at": "2025-01-01T09:00:00+00:00",
        "promised_delivery_at": "2025-01-05T09:00:00+00:00",
        "destination_region": "north",
        "warehouse_id": "wh-1",
        "carrier_id": "carrier-1",
        "service_level": "standard",
        "inventory_status_at_order": "in_stock",
    }])
    events = pd.DataFrame([{
        "order_id": "o-1",
        "event_type": "dispatched",
        "event_at": event_time,
        "route_region": "north",
        "carrier_event_code": "DSP",
    }])
    orders_path, events_path = tmp_path / "orders.csv", tmp_path / "events.csv"
    orders.to_csv(orders_path, index=False)
    events.to_csv(events_path, index=False)
    return orders_path, events_path


def test_operational_contract_accepts_timezone_aware_data(tmp_path):
    orders, events = write_inputs(tmp_path)
    result = validate_operational_data(orders, events)
    assert result["validation"] == "passed"
    assert result["orders"] == 1
    assert result["orders_without_delivery_event"] == 1


def test_operational_contract_rejects_timezone_naive_timestamps(tmp_path):
    orders, events = write_inputs(tmp_path)
    frame = pd.read_csv(orders)
    frame.loc[0, "order_placed_at"] = "2025-01-01 09:00:00"
    frame.to_csv(orders, index=False)
    with pytest.raises(ValueError, match="explicit timezone"):
        validate_operational_data(orders, events)


def test_operational_contract_rejects_events_before_order(tmp_path):
    orders, events = write_inputs(tmp_path, "2024-12-31T09:00:00+00:00")
    with pytest.raises(ValueError, match="before its order_placed_at"):
        validate_operational_data(orders, events)
