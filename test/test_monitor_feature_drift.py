import pandas as pd

from analysis.monitor_feature_drift import (
    CATEGORICAL, NUMERIC, compare_feature_drift,
)


def test_feature_drift_flags_shifted_operational_feature(tmp_path):
    reference = {}
    current = {}
    for column in NUMERIC:
        reference[column] = [0.0, 1.0, 2.0, 3.0] * 25
        current[column] = [100.0, 101.0, 102.0, 103.0] * 25
    for column in CATEGORICAL:
        reference[column] = ["north"] * 100
        current[column] = ["south"] * 100
    ref_path, cur_path = tmp_path/"reference.csv", tmp_path/"current.csv"
    pd.DataFrame(reference).to_csv(ref_path,index=False)
    pd.DataFrame(current).to_csv(cur_path,index=False)
    result = compare_feature_drift(ref_path,cur_path)
    assert result["screening_status"] == "potential_shift_review"
    assert "destination_region" in result["features_at_or_above_0_2"]


def test_feature_drift_requires_model_features(tmp_path):
    ref_path, cur_path = tmp_path/"reference.csv", tmp_path/"current.csv"
    pd.DataFrame({"x":[1]}).to_csv(ref_path,index=False)
    pd.DataFrame({"x":[2]}).to_csv(cur_path,index=False)
    try:
        compare_feature_drift(ref_path,cur_path)
    except ValueError as exc:
        assert "missing model feature columns" in str(exc)
    else:
        raise AssertionError("Expected feature schema validation error")
