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
    assert data.dispatch_over_5_days.tolist() == [1, 0]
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


def test_builder_never_joins_a_future_warehouse_snapshot(tmp_path):
    op, ep = _inputs(tmp_path)
    snapshots = pd.DataFrame([
        {"snapshot_at":"2025-01-09T09:00:00+00:00","warehouse_id":"w1","backlog_count":12,"capacity_indicator":0.8,"carrier_route_id":"r1","recent_dispatched_orders":30,"recent_over_5_day_dispatch_rate":0.2},
        {"snapshot_at":"2025-01-11T10:00:00+00:00","warehouse_id":"w1","backlog_count":99,"capacity_indicator":0.1,"carrier_route_id":"r9","recent_dispatched_orders":90,"recent_over_5_day_dispatch_rate":0.9},
    ])
    sp = tmp_path / "snapshots.csv"
    snapshots.to_csv(sp,index=False)
    data, report = build_dispatch_dataset(op, ep, sp, threshold_days=5)
    # Order b was placed on Jan 10: use Jan 9, never Jan 11.
    assert data.iloc[1].backlog_count == 12
    assert data.iloc[1].carrier_route_id == "r1"
    assert report["rows_with_snapshot"] == 1


def test_builder_uses_training_period_as_history_for_future_period(tmp_path):
    orders_path, events_path = _inputs(tmp_path)
    all_orders = pd.read_csv(orders_path)
    all_events = pd.read_csv(events_path)
    history_orders = tmp_path / "history_orders.csv"
    history_events = tmp_path / "history_events.csv"
    current_orders = tmp_path / "current_orders.csv"
    current_events = tmp_path / "current_events.csv"
    all_orders.iloc[[0]].to_csv(history_orders,index=False)
    all_events.loc[all_events.order_id.eq("a")].to_csv(history_events,index=False)
    all_orders.iloc[[1,2]].to_csv(current_orders,index=False)
    all_events.loc[all_events.order_id.eq("b")].to_csv(current_events,index=False)

    data, report = build_dispatch_dataset(
        current_orders, current_events, threshold_days=5,
        history_orders_path=history_orders, history_events_path=history_events,
    )
    assert len(data) == 1
    assert data.iloc[0].order_id == "b"
    assert data.iloc[0].warehouse_prior_dispatch_count == 1
    assert data.iloc[0].warehouse_prior_over_5_day_rate == 1.0
    assert report["history_orders_used_for_lagged_features"] == 1
