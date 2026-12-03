import numpy as np
from fastapi.testclient import TestClient

import api.main as api


VALID_PAYLOAD = {
    "order_id": "pseudo-order-123",
    "price": 29.99,
    "quantity": 2,
    "category": "Electronics",
    "customer_segment": "Returning",
    "channel": "Organic",
    "device_type": "Mobile",
    "order_dayofweek": 1,
    "order_month": 11,
}


def test_health_is_live_but_readiness_requires_model():
    with TestClient(api.app) as client:
        api.model = None
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503


def test_prediction_is_unavailable_without_validated_model():
    with TestClient(api.app) as client:
        api.model = None
        response = client.post("/predict", json=VALID_PAYLOAD)
        assert response.status_code == 503


def test_prediction_input_validation_rejects_invalid_values():
    with TestClient(api.app) as client:
        payload = {**VALID_PAYLOAD, "order_month": 13}
        response = client.post("/predict", json=payload)
        assert response.status_code == 422


def test_prediction_response_contract_with_stub_model(caplog):
    caplog.set_level("INFO")
    class StubModel:
        def predict(self, frame):
            assert frame.loc[0, "order_value"] == 59.98
            return np.array([1])

        def predict_proba(self, frame):
            return np.array([[0.2, 0.8]])

    with TestClient(api.app) as client:
        api.model = StubModel()
        response = client.post("/predict", json=VALID_PAYLOAD)
        assert response.status_code == 200
        assert response.json() == {
            "dispatch_over_5_days": 1,
            "dispatch_over_5_days_probability": 0.8,
            "prediction_label": "Over 5 days to dispatch",
        }
        assert "prediction_event=" in caplog.text
        assert "pseudo-order-123" in caplog.text
        assert '"price"' not in caplog.text
        api.model = None


def test_metrics_endpoint_exposes_aggregate_request_counts_only():
    with TestClient(api.app) as client:
        api.model = None
        client.get("/health")
        response = client.get("/metrics")
        assert response.status_code == 200
        payload = response.json()
        assert "requests" in payload
        assert any(key.startswith("/health|") for key in payload["requests"])
        assert "payload" not in response.text
