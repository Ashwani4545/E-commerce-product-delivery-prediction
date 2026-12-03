"""Build a leakage-safe order-to-dispatch modelling table from operational events.

Only orders with a recorded dispatch event receive a target. Features are
constructed from order-time fields and snapshots/history strictly available
before the order timestamp. Open/cancelled orders are counted and excluded.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ORDER_REQUIRED = [
    "order_id", "order_placed_at", "destination_region", "warehouse_id",
    "carrier_id", "service_level", "inventory_status_at_order",
]
EVENT_REQUIRED = ["order_id", "event_type", "event_at"]
SNAPSHOT_REQUIRED = [
    "snapshot_at", "warehouse_id", "backlog_count", "capacity_indicator",
    "carrier_route_id", "recent_dispatched_orders",
    "recent_over_5_day_dispatch_rate",
]


def _timestamps(frame: pd.DataFrame, column: str, label: str) -> pd.Series:
    raw = frame[column].astype("string").str.strip()
    has_zone = raw.str.contains(r"(?:Z|[+-]\d{2}:\d{2})$", regex=True, na=False)
    if raw.isna().any() or not has_zone.all():
        raise ValueError(f"{label}.{column} must contain ISO-8601 timestamps with explicit timezones.")
    parsed = pd.to_datetime(raw, utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{label}.{column} contains invalid timestamps.")
    return parsed


def build_dispatch_dataset(orders_path: Path, events_path: Path,
                           snapshots_path: Path | None = None,
                           threshold_days: int = 5,
                           history_orders_path: Path | None = None,
                           history_events_path: Path | None = None) -> tuple[pd.DataFrame, dict]:
    if threshold_days != 5:
        raise ValueError("The current target contract is fixed at five days; update target naming and downstream API contracts before changing it.")
    current_orders = pd.read_csv(orders_path, dtype={"order_id": "string"})
    current_events = pd.read_csv(events_path, dtype={"order_id": "string"})
    missing_orders = sorted(set(ORDER_REQUIRED) - set(current_orders.columns))
    missing_events = sorted(set(EVENT_REQUIRED) - set(current_events.columns))
    if missing_orders or missing_events:
        raise ValueError(f"Missing required columns: orders={missing_orders}, events={missing_events}")
    if current_orders.empty or current_events.empty:
        raise ValueError("Current orders and events files must both contain records.")
    if current_orders.order_id.isna().any() or current_orders.order_id.str.strip().eq("").any():
        raise ValueError("orders.order_id must be non-empty.")
    if current_orders.order_id.duplicated().any():
        raise ValueError("orders.order_id must be unique.")
    current_ids = set(current_orders.order_id)
    current_order_count = len(current_orders)
    if not set(current_events.order_id).issubset(current_ids):
        raise ValueError("Current events contain order IDs absent from current orders.")

    if (history_orders_path is None) != (history_events_path is None):
        raise ValueError("Provide both --history-orders and --history-events, or neither.")
    if history_orders_path is not None:
        history_orders = pd.read_csv(history_orders_path, dtype={"order_id": "string"})
        history_events = pd.read_csv(history_events_path, dtype={"order_id": "string"})
        missing_history_orders = sorted(set(ORDER_REQUIRED) - set(history_orders.columns))
        missing_history_events = sorted(set(EVENT_REQUIRED) - set(history_events.columns))
        if missing_history_orders or missing_history_events:
            raise ValueError(f"Missing history columns: orders={missing_history_orders}, events={missing_history_events}")
        history_ids = set(history_orders.order_id)
        if history_ids & current_ids:
            raise ValueError("History and current orders must not contain duplicate order IDs.")
        if not set(history_events.order_id).issubset(history_ids):
            raise ValueError("History events contain order IDs absent from history orders.")
        orders = pd.concat([history_orders, current_orders], ignore_index=True)
        events = pd.concat([history_events, current_events], ignore_index=True)
    else:
        orders = current_orders.copy()
        events = current_events.copy()
    orders["_placed_at"] = _timestamps(orders, "order_placed_at", "orders")
    events["_event_at"] = _timestamps(events, "event_at", "events")
    if history_orders_path is not None:
        history_ids = set(orders.loc[~orders.order_id.isin(current_ids), "order_id"])
        history_max = orders.loc[orders.order_id.isin(history_ids), "_placed_at"].max()
        current_min = orders.loc[orders.order_id.isin(current_ids), "_placed_at"].min()
        if history_max >= current_min:
            raise ValueError("History orders must all precede the current period.")
    placed = orders.set_index("order_id")["_placed_at"]
    if (events._event_at < events.order_id.map(placed)).any():
        raise ValueError("An event occurs before its order was placed.")

    dispatches = events.loc[events.event_type.eq("dispatched")].sort_values("_event_at")
    dispatch_event_counts = dispatches.groupby("order_id").size()
    orders_with_multiple_dispatch_events = int((dispatch_event_counts > 1).sum())
    # The first dispatch event is the current order-level target convention.
    # Multi-package/split shipments must be reviewed with the source owner.
    first_dispatch = dispatches.drop_duplicates("order_id", keep="first").set_index("order_id")["_event_at"]
    orders["_dispatched_at"] = orders.order_id.map(first_dispatch)
    orders["_elapsed_days"] = (orders._dispatched_at - orders._placed_at).dt.total_seconds() / 86400
    orders = orders.sort_values("_placed_at", kind="stable").reset_index(drop=True)

    # The first authoritative dispatch event is the label timestamp. Rows with
    # no dispatch event are right-censored/open and are not assigned class 0.
    observed = orders.loc[orders._dispatched_at.notna()].copy()
    if observed.empty:
        raise ValueError("No orders have an observed dispatched event; no target can be built.")
    observed["dispatch_over_5_days"] = (
        observed._elapsed_days >= (threshold_days + 1)
    ).astype("int8")
    observed["order_dayofweek"] = observed._placed_at.dt.dayofweek
    observed["order_month"] = observed._placed_at.dt.month

    # Lagged history: only outcomes whose dispatch timestamp is strictly
    # earlier than the current order placement are eligible.
    for entity, prefix in (("warehouse_id", "warehouse"), ("carrier_id", "carrier")):
        history: dict[str, list[tuple[pd.Timestamp, int]]] = {}
        counts, rates = [], []
        for _, row in observed.iterrows():
            key = str(row[entity])
            entries = history.get(key, [])
            cutoff = row["_placed_at"]
            eligible = [label for timestamp, label in entries if timestamp < cutoff]
            counts.append(len(eligible))
            rates.append(float(sum(eligible) / len(eligible)) if eligible else float("nan"))
            if pd.notna(row["_dispatched_at"]):
                history.setdefault(key, []).append((row["_dispatched_at"], int(row["dispatch_over_5_days"])))
        observed[f"{prefix}_prior_dispatch_count"] = counts
        observed[f"{prefix}_prior_over_5_day_rate"] = rates

    if snapshots_path is not None:
        snapshots = pd.read_csv(snapshots_path)
        missing = sorted(set(SNAPSHOT_REQUIRED) - set(snapshots.columns))
        if missing:
            raise ValueError(f"Snapshots file is missing columns: {missing}")
        snapshots = snapshots.copy()
        snapshots["_snapshot_at"] = _timestamps(snapshots, "snapshot_at", "snapshots")
        snapshots = snapshots.sort_values("_snapshot_at")
        observed = pd.merge_asof(
            observed.sort_values("_placed_at"),
            snapshots.sort_values("_snapshot_at"),
            left_on="_placed_at", right_on="_snapshot_at",
            by="warehouse_id", direction="backward", allow_exact_matches=True,
        )
        observed["_has_snapshot"] = observed["_snapshot_at"].notna()
        # Remove the timestamp helper and ensure the snapshot is never from the future.
        observed = observed.drop(columns=["_snapshot_at"], errors="ignore")
    else:
        observed["_has_snapshot"] = False
        for col in SNAPSHOT_REQUIRED[2:]:
            observed[col] = float("nan") if col not in {"carrier_route_id"} else "unknown"

    # Context rows contribute only to strictly prior history; return current
    # period rows only so the external validation table stays independent.
    observed = observed.loc[observed.order_id.isin(current_ids)].copy()
    if observed.empty:
        raise ValueError("No current-period orders have an observed dispatched event.")
    current_multi_dispatch = int((dispatch_event_counts.reindex(list(current_ids)).fillna(0) > 1).sum())
    snapshot_match_count = int(observed["_has_snapshot"].sum())

    feature_columns = [
        "order_id", "order_placed_at", "destination_region", "warehouse_id",
        "carrier_id", "service_level", "inventory_status_at_order",
        "package_weight_kg", "package_length_cm", "package_width_cm",
        "package_height_cm", "order_dayofweek", "order_month",
        "backlog_count", "capacity_indicator", "carrier_route_id",
        "recent_dispatched_orders", "recent_over_5_day_dispatch_rate",
        "warehouse_prior_dispatch_count", "warehouse_prior_over_5_day_rate",
        "carrier_prior_dispatch_count", "carrier_prior_over_5_day_rate",
        "dispatch_over_5_days",
    ]
    for col in feature_columns:
        if col not in observed.columns:
            observed[col] = float("nan")
    result = observed[feature_columns].copy()
    result["dispatch_over_5_days"] = result["dispatch_over_5_days"].astype("int8")
    report = {
        "orders_received": int(current_order_count),
        "history_orders_used_for_lagged_features": int(len(orders) - current_order_count),
        "orders_with_observed_dispatch": int(len(observed)),
        "orders_without_dispatch_event_excluded_as_censored": int(current_order_count - len(observed)),
        "orders_with_multiple_dispatch_events": current_multi_dispatch,
        "dispatch_event_policy": "earliest dispatched event per order; source owner must confirm this is correct for split shipments",
        "threshold_days": threshold_days,
        "target": "1 when elapsed order-to-dispatch whole days > threshold_days",
        "feature_availability": "order-time fields and latest warehouse snapshot at or before order placement; lagged outcomes strictly before order placement",
        "rows_with_snapshot": snapshot_match_count if snapshots_path is not None else 0,
    }
    return result, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", required=True, type=Path)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--snapshots", type=Path)
    parser.add_argument("--history-orders", type=Path, help="Optional earlier-period orders used only to construct lagged history features.")
    parser.add_argument("--history-events", type=Path, help="Dispatch events corresponding to --history-orders.")
    parser.add_argument("--threshold-days", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    dataset, report = build_dispatch_dataset(
        args.orders, args.events, args.snapshots, args.threshold_days,
        args.history_orders, args.history_events
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(args.output, index=False)
    rendered = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
