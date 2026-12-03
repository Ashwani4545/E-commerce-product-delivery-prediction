import pandas as pd
import pytest

from pipelines.train import validate_external_period
from analysis.feature_signal_audit import load_data


def test_external_validation_rejects_overlapping_order_ids():
    training = pd.DataFrame({"order_date": ["2025-01-01"], "order_id": ["A-1"]})
    future = pd.DataFrame({"order_date": ["2025-01-10"], "order_id": ["A-1"]})
    with pytest.raises(ValueError, match="order IDs must not overlap"):
        validate_external_period(training, future)


def test_external_validation_rejects_duplicate_order_ids():
    training = pd.DataFrame({"order_date": ["2025-01-01"], "order_id": ["A-1"]})
    future = pd.DataFrame({"order_date": ["2025-01-10", "2025-01-11"], "order_id": ["B-1", "B-1"]})
    with pytest.raises(ValueError, match="must be present and unique"):
        validate_external_period(training, future)


def test_external_validation_requires_order_ids_on_both_exports():
    training = pd.DataFrame({"order_date": ["2025-01-01"], "order_id": ["A-1"]})
    future = pd.DataFrame({"order_date": ["2025-01-10"]})
    with pytest.raises(ValueError, match="Both training and external"):
        validate_external_period(training, future)


def test_external_validation_rejects_non_future_period():
    training = pd.DataFrame({"order_date": ["2025-01-10"], "order_id": ["A-1"]})
    future = pd.DataFrame({"order_date": ["2025-01-10"], "order_id": ["B-1"]})
    with pytest.raises(ValueError, match="strictly later"):
        validate_external_period(training, future)


def test_feature_audit_rejects_threshold_that_breaks_target_name(tmp_path):
    with pytest.raises(ValueError, match="fixed dispatch_over_5_days"):
        load_data(tmp_path / "does-not-need-to-exist.csv", threshold_days=7)
