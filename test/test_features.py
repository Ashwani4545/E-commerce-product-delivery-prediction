from pipelines.train import NUMERIC_FEATURES, CATEGORICAL_FEATURES

def test_feature_contract_is_consistent():
    assert "order_value" in NUMERIC_FEATURES
    assert {"category", "customer_segment", "channel", "device_type"} == set(CATEGORICAL_FEATURES)
    assert "customer_risk_score" not in NUMERIC_FEATURES
