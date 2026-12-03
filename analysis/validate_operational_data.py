"""Validate source-owned order and dispatch-event data before model development.

This validates structure and chronology only. It does not fabricate records,
infer missing dispatch outcomes, or train a model.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

ORDER_COLUMNS = [
    "order_id", "order_placed_at",
    "destination_region", "warehouse_id", "carrier_id", "service_level",
    "inventory_status_at_order",
]
EVENT_COLUMNS = [
    "order_id", "event_type", "event_at", "route_region", "carrier_event_code",
]
SNAPSHOT_COLUMNS = [
    "snapshot_at", "warehouse_id", "backlog_count", "capacity_indicator",
    "carrier_route_id", "recent_dispatched_orders", "recent_over_5_day_dispatch_rate",
]
EVENT_TYPES = {
    "picked", "packed", "dispatched", "in_transit", "out_for_delivery",
    "delivered", "exception", "returned", "cancelled",
}
TZ_SUFFIX = re.compile(r"(?:Z|[+-]\d{2}:\d{2})$")


def read_csv(path: Path, required: list[str], label: str) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"{label} file not found: {path}")
    frame = pd.read_csv(path, dtype={"order_id": "string"})
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"{label} file is missing columns: {', '.join(missing)}")
    if frame.empty:
        raise ValueError(f"{label} file has a header but no records.")
    return frame


def parse_aware_timestamp(frame: pd.DataFrame, column: str, label: str) -> pd.Series:
    values = frame[column].astype("string").str.strip()
    invalid_zone = values.isna() | ~values.str.contains(TZ_SUFFIX, na=False)
    if invalid_zone.any():
        raise ValueError(
            f"{label}.{column} must use ISO-8601 timestamps with an explicit "
            "timezone (for example 2025-04-20T14:30:00+05:30 or Z)."
        )
    parsed = pd.to_datetime(values, utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{label}.{column} contains invalid timestamps.")
    return parsed


def validate_operational_data(orders_path: Path, events_path: Path,
                              snapshots_path: Path | None = None) -> dict:
    orders = read_csv(orders_path, ORDER_COLUMNS, "orders")
    events = read_csv(events_path, EVENT_COLUMNS, "events")

    if orders["order_id"].isna().any() or orders["order_id"].str.strip().eq("").any():
        raise ValueError("orders.order_id must be non-empty.")
    if orders["order_id"].duplicated().any():
        raise ValueError("orders.order_id must be unique (one row per order).")
    if events["order_id"].isna().any() or events["order_id"].str.strip().eq("").any():
        raise ValueError("events.order_id must be non-empty.")

    orders = orders.copy()
    events = events.copy()
    orders["_placed_at"] = parse_aware_timestamp(orders, "order_placed_at", "orders")
    orders["_promised_at"] = parse_aware_timestamp(
        orders, "promised_delivery_at", "orders"
    )
    events["_event_at"] = parse_aware_timestamp(events, "event_at", "events")

    if (orders["_promised_at"] < orders["_placed_at"]).any():
        raise ValueError("promised_delivery_at cannot be earlier than order_placed_at.")
    if not set(events["order_id"]).issubset(set(orders["order_id"])):
        raise ValueError("events contains order_id values absent from orders.")
    unknown_types = sorted(set(events["event_type"].dropna()) - EVENT_TYPES)
    if unknown_types:
        raise ValueError(f"events contains unsupported event_type values: {unknown_types}")

    placed_lookup = orders.set_index("order_id")["_placed_at"]
    event_placed = events["order_id"].map(placed_lookup)
    if (events["_event_at"] < event_placed).any():
        raise ValueError("An event timestamp occurs before its order_placed_at.")

    snapshot_count = None
    if snapshots_path is not None:
        snapshots = read_csv(snapshots_path, SNAPSHOT_COLUMNS, "snapshots")
        parse_aware_timestamp(snapshots, "snapshot_at", "snapshots")
        for column in ("backlog_count", "recent_dispatched_orders", "recent_over_5_day_dispatch_rate"):
            values = pd.to_numeric(snapshots[column], errors="coerce")
            if values.isna().any():
                raise ValueError(f"snapshots.{column} must contain numeric values.")
        if ((pd.to_numeric(snapshots["recent_over_5_day_dispatch_rate"]) < 0) | (pd.to_numeric(snapshots["recent_over_5_day_dispatch_rate"]) > 1)).any():
            raise ValueError("snapshots.recent_over_5_day_dispatch_rate must be between 0 and 1.")
        snapshot_count = int(len(snapshots))

    dispatched_ids = set(events.loc[events["event_type"] == "dispatched", "order_id"])
    return {
        "orders": int(len(orders)),
        "events": int(len(events)),
        "orders_with_dispatch_event": len(dispatched_ids),
        "orders_without_dispatch_event": int(len(orders) - len(dispatched_ids)),
        "snapshots": snapshot_count,
        "timezone": "timestamps parsed to UTC after requiring explicit ISO-8601 offsets",
        "labeling_note": (
            "Only orders with an authoritative dispatched event have an observed order-to-dispatch "
            "duration. Still-open, cancelled, returned, and split orders need explicit "
            "eligibility and censoring policies."
        ),
        "validation": "passed",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", required=True, type=Path)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--snapshots", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    result = validate_operational_data(args.orders, args.events, args.snapshots)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
