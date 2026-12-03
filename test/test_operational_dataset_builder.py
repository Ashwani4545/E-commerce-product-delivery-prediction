import pandas as pd
import pytest

from analysis.build_dispatch_dataset import build_dispatch_dataset


def _inputs(tmp_path):
    orders = pd.DataFrame([
        {"order_id":"a","order_placed_at":"2025-01-01T09:00:00+00:00","destination_region":"north","warehouse_id":"w1","carrier_id":"c1","service_level":"standard","inventory_status_at_order":"in_stock","package_weight_kg":1.0},
        {"order_id":"b","order_placed_at":"2025-01-10T09:00:00+00:00","destination_region":"north","warehouse_id":"w1","carrier_id":"c1","service_level":"standard","inventory_status_at_order":"in_stock","package_weight_kg":2.0},
        {"order_id":"c","order_placed_at":"2025-01-11T09:00:00+00:00","destination_region":"south","warehouse_id":"w2","carrier_id":"c2","service_level":"express","inventory_status_at_order":"backorder","package_weight_kg":1.5},
    ])
    events = pd.DataFrame([
        {"order_id":"a","event_type":"dispatched","event_at":"2025-01-08T09:00:00+00:00"},
        {"order_id":"b","event_type":"dispatched","event_at":"2025-01-15T09:00:00+00:00"},
    ])
    op, ep = tmp_path/"orders.csv", tmp_path/"events.csv"
    orders.to_csv(op,index=False); events.to_csv(ep,index=False)
    return op, ep


def test_builder_labels_dispatched_orders_and_excludes_censored(tmp_path):
    op, ep = _inputs(tmp_path)
    data, report = build_dispatch_dataset(op, ep, threshold_days=5)
    assert data.dispatch_over_5_days.tolist() == [1, 1]
    assert report["orders_without_dispatch_event_excluded_as_censored"] == 1
    assert report["orders_with_observed_dispatch"] == 2


def test_builder_uses_only_strictly_prior_entity_history(tmp_path):
    op, ep = _inputs(tmp_path)
    data, _ = build_dispatch_dataset(op, ep, threshold_days=5)
    # Order b was placed after order a's dispatch; it may use a's outcome.
    assert data.iloc[0].warehouse_prior_dispatch_count == 0
    assert data.iloc[1].warehouse_prior_dispatch_count == 1
    assert data.iloc[1].warehouse_prior_over_5_day_rate == 1.0


def test_builder_rejects_timezone_naive_events(tmp_path):
    op, ep = _inputs(tmp_path)
    events = pd.read_csv(ep)
    events.loc[0, "event_at"] = "2025-01-08 09:00:00"
    events.to_csv(ep,index=False)
    with pytest.raises(ValueError, match="explicit timezones"):
        build_dispatch_dataset(op, ep)
