import pandas as pd
import pytest

from analysis.monitor_dispatch_model import evaluate_prediction_log


def test_monitor_excludes_unobserved_outcomes_and_scores_observed(tmp_path):
    path = tmp_path / "predictions.csv"
    pd.DataFrame([
        {"order_id":"a","prediction_at":"2025-01-01T09:00:00+00:00","probability":0.9,"dispatched_at":"2025-01-08T09:00:00+00:00"},
        {"order_id":"b","prediction_at":"2025-01-02T09:00:00+00:00","probability":0.1,"dispatched_at":"2025-01-04T09:00:00+00:00"},
        {"order_id":"c","prediction_at":"2025-01-03T09:00:00+00:00","probability":0.8,"dispatched_at":""},
    ]).to_csv(path,index=False)
    result = evaluate_prediction_log(path, threshold_days=5)
    assert result["predictions_received"] == 3
    assert result["outcomes_observed"] == 2
    assert result["outcomes_pending_or_missing"] == 1
    assert result["positive_rate_observed"] == 0.5
    assert result["metrics"]["roc_auc"] == 1.0


def test_monitor_rejects_dispatch_before_prediction(tmp_path):
    path = tmp_path / "predictions.csv"
    pd.DataFrame([
        {"order_id":"a","prediction_at":"2025-01-02T09:00:00+00:00","probability":0.5,"dispatched_at":"2025-01-01T09:00:00+00:00"},
    ]).to_csv(path,index=False)
    with pytest.raises(ValueError, match="cannot occur before"):
        evaluate_prediction_log(path)


def test_monitor_requires_timezone_offsets(tmp_path):
    path = tmp_path / "predictions.csv"
    pd.DataFrame([
        {"order_id":"a","prediction_at":"2025-01-02 09:00:00","probability":0.5,"dispatched_at":""},
    ]).to_csv(path,index=False)
    with pytest.raises(ValueError, match="explicit timezone"):
        evaluate_prediction_log(path)
