import sys

import pytest

if sys.version_info < (3, 11):
    pytest.skip("API smoke test targets the Python 3.11 runtime", allow_module_level=True)

fastapi = pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from haulos.main import create_app


def test_api_smoke_flow():
    client = TestClient(create_app())

    agent_response = client.post(
        "/agents",
        json={
            "agent_id": "amr-1",
            "agent_type": "amr",
            "capabilities": ["tow"],
            "zones": ["receiving", "buffer"],
            "payload_kg": 200,
            "battery_pct": 90,
            "current_zone": "receiving",
        },
    )
    assert agent_response.status_code == 201

    mission_response = client.post(
        "/missions",
        json={
            "mission_id": "mission-1",
            "source": "receiving",
            "destination": "buffer",
            "load_type": "pallet",
            "priority": 5,
            "required_capabilities": ["tow"],
            "allowed_zones": ["receiving", "buffer"],
            "min_payload_kg": 50,
        },
    )
    assert mission_response.status_code == 201

    step_response = client.post("/router/step")
    assert step_response.status_code == 200
    assert step_response.json()["action"] == "assigned"

    state_response = client.get("/state")
    assert state_response.status_code == 200
    state_payload = state_response.json()
    assert state_payload["missions"][0]["assigned_agent_id"] == "amr-1"

    events_response = client.get("/events")
    assert events_response.status_code == 200
    assert any(event["kind"] == "mission_assigned" for event in events_response.json())
