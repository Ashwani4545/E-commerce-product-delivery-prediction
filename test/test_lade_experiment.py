import pandas as pd

from experiments.lade_last_mile.run_eta_experiment import parse_event_time, prepare


def test_parse_lade_compact_timestamp():
    parsed = parse_event_time(pd.Series(["20210318090123", "20210318101530"]))
    assert parsed.notna().all()
    assert parsed.iloc[0] == pd.Timestamp("2021-03-18 09:01:23")


def test_prepare_is_chronological_and_excludes_post_outcome_fields():
    raw = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "accept_time": [
            "20210318090000", "20210318080000",
            "20210318110000", "20210318100000",
        ],
        "delivery_time": [
            "20210318094000", "20210318081000",
            "20210318115000", "20210318102000",
        ],
        "city": ["Jilin"] * 4,
        "region_id": [1, 1, 2, 2],
        "aoi_id": [10, 10, 11, 11],
        "aoi_type": [2, 2, 3, 3],
        "lng": [126.5, 126.5, 126.6, 126.6],
        "lat": [43.8, 43.8, 43.9, 43.9],
        "courier_id": [99, 99, 100, 100],
        "delivery_gps_lng": [126.5] * 4,
        "ds": [318] * 4,
    })
    X, y, audit = prepare(raw, minimum_rows=1)
    assert y.tolist() == [10.0, 40.0, 20.0, 50.0]
    assert audit["usable_rows"] == 4
    assert X.index.tolist() == [0, 1, 2, 3]
    assert "courier_id" not in X.columns
    assert "delivery_gps_lng" not in X.columns
    assert "ds" not in X.columns


def test_prepare_counts_invalid_and_nonpositive_durations():
    raw = pd.DataFrame({
        "accept_time": ["20210318090000", "not-a-time", "20210318100000"],
        "delivery_time": ["20210318093000", "20210318103000", "20210318095900"],
    })
    try:
        prepare(raw)
    except ValueError as exc:
        assert "valid positive-duration rows" in str(exc)
    else:
        raise AssertionError("Expected insufficient-valid-rows error")



def test_parse_lade_month_day_timestamp_without_year():
    parsed = parse_event_time(pd.Series(["09-25 08:08:00", "09-25 11:32:00"]))
    assert parsed.notna().all()
    assert parsed.iloc[0] == pd.Timestamp("2000-09-25 08:08:00")
    assert (parsed.iloc[1] - parsed.iloc[0]).total_seconds() == 3 * 60 * 60 + 24 * 60


def test_prepare_accepts_actual_lade_timestamp_format():
    raw = pd.DataFrame({
        "accept_time": ["09-25 08:08:00", "09-25 09:11:00"],
        "delivery_time": ["09-25 11:32:00", "09-25 15:00:00"],
        "city": ["Jilin", "Jilin"],
        "region_id": [31, 31],
        "aoi_id": [94, 94],
        "aoi_type": [14, 14],
        "lng": [126.56526, 126.56519],
        "lat": [43.84112, 43.84110],
    })
    X, y, audit = prepare(raw, minimum_rows=1)
    assert audit["usable_rows"] == 2
    assert y.tolist() == [204.0, 349.0]
    assert X["accept_hour_sin"].notna().all()
