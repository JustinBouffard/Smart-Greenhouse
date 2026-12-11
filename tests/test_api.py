import pytest
from fastapi.testclient import TestClient

from edge.greenhouse.api import create_app


class FakeActuators:
    def __init__(self, accepted=True):
        self.accepted = accepted
        self.calls = []

    def run(self, name, seconds, reason):
        self.calls.append((name, seconds, reason))
        return self.accepted


@pytest.fixture
def api_key():
    return "test-only-api-key"


@pytest.fixture
def actuators():
    return FakeActuators()


@pytest.fixture
def client(actuators, api_key):
    with TestClient(create_app(actuators, api_key, pump_duration_s=3)) as test_client:
        yield test_client


def test_health_returns_ok(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.text == "ok"


def test_post_pump_without_key_returns_401_and_does_not_run_pump(client, actuators):
    response = client.post("/pump")

    assert response.status_code == 401
    assert actuators.calls == []


def test_post_pump_with_invalid_key_returns_401(client, actuators):
    response = client.post("/pump", headers={"X-API-Key": "wrong"})

    assert response.status_code == 401
    assert actuators.calls == []


def test_post_pump_with_valid_key_runs_pump(client, actuators, api_key):
    response = client.post("/pump", headers={"x-api-key": api_key})

    assert response.status_code == 202
    assert response.json() == {
        "status": "accepted",
        "pump_seconds": 3,
        "reason": "MANUAL_API",
    }
    assert actuators.calls == [("pump", 3, "MANUAL_API")]


def test_post_pump_reports_busy_actuator(api_key):
    actuators = FakeActuators(accepted=False)
    client = TestClient(create_app(actuators, api_key, pump_duration_s=3))

    response = client.post("/pump", headers={"X-API-Key": api_key})

    assert response.status_code == 409
    assert response.json()["detail"] == "Pump is already active"
