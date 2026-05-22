from haulos.domain.enums import AgentState
from haulos.domain.models import Agent, Mission
from haulos.policy import check_admissibility


def build_mission(**overrides):
    payload = {
        "mission_id": "mission-1",
        "source": "receiving",
        "destination": "buffer",
        "load_type": "pallet",
        "priority": 10,
        "required_capabilities": {"tow"},
        "allowed_zones": {"receiving", "buffer"},
        "min_payload_kg": 100,
    }
    payload.update(overrides)
    return Mission(**payload)


def build_agent(**overrides):
    payload = {
        "agent_id": "agent-1",
        "agent_type": "amr",
        "capabilities": {"tow"},
        "zones": {"receiving", "buffer"},
        "payload_kg": 120,
        "battery_pct": 80,
        "state": AgentState.IDLE,
        "current_zone": "receiving",
    }
    payload.update(overrides)
    return Agent(**payload)


def test_admissibility_accepts_valid_agent():
    decision = check_admissibility(build_mission(), build_agent())

    assert decision.admissible is True
    assert decision.rejections == []


def test_admissibility_rejects_missing_capability():
    decision = check_admissibility(build_mission(), build_agent(capabilities={"lift"}))

    assert decision.admissible is False
    assert [rejection.code for rejection in decision.rejections] == ["missing_capabilities"]


def test_admissibility_rejects_zone_mismatch():
    decision = check_admissibility(build_mission(), build_agent(zones={"receiving"}))

    assert decision.admissible is False
    assert [rejection.code for rejection in decision.rejections] == ["zone_incompatible"]


def test_admissibility_rejects_payload_mismatch():
    decision = check_admissibility(build_mission(), build_agent(payload_kg=80))

    assert decision.admissible is False
    assert [rejection.code for rejection in decision.rejections] == ["payload_too_low"]


def test_admissibility_rejects_low_battery():
    decision = check_admissibility(build_mission(), build_agent(battery_pct=10))

    assert decision.admissible is False
    assert [rejection.code for rejection in decision.rejections] == ["battery_below_threshold"]


def test_admissibility_rejects_non_idle_agent():
    decision = check_admissibility(build_mission(), build_agent(state=AgentState.BUSY))

    assert decision.admissible is False
    assert [rejection.code for rejection in decision.rejections] == ["agent_not_idle"]
