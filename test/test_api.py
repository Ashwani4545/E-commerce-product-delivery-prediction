from fastapi.testclient import TestClient
from api import main

class DummyModel:
    def predict(self, frame):
        assert "order_value" in frame.columns
        return [1]
    def predict_proba(self, frame):
        return [[0.2, 0.8]]

client = TestClient(main.app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_prediction_returns_delay_probability(monkeypatch):
    monkeypatch.setattr(main, "model", DummyModel())
    payload = {
        "price": 29.99, "quantity": 2, "category": "Electronics",
        "customer_segment": "Regular", "channel": "Direct",
        "device_type": "Mobile", "order_dayofweek": 1, "order_month": 11,
    }
    response = client.post("/predict", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["delivery_delayed"] == 1
    assert body["delay_probability"] == 0.8
    assert body["prediction_label"] == "Delayed"

def test_prediction_requires_trained_model(monkeypatch):
    monkeypatch.setattr(main, "model", None)
    payload = {
        "price": 10, "quantity": 1, "category": "Home",
        "customer_segment": "New", "channel": "Direct",
        "device_type": "Mobile", "order_dayofweek": 0, "order_month": 1,
    }
    assert client.post("/predict", json=payload).status_code == 503
