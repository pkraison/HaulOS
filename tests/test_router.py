from haulos.domain.enums import AgentState, MissionStatus
from haulos.domain.models import Agent, Mission
from haulos.router import MissionRouter


def build_agent(agent_id, **overrides):
    payload = {
        "agent_id": agent_id,
        "agent_type": "amr",
        "capabilities": {"tow"},
        "zones": {"receiving", "buffer", "line"},
        "payload_kg": 200,
        "battery_pct": 80,
        "state": AgentState.IDLE,
        "current_zone": "receiving",
    }
    payload.update(overrides)
    return Agent(**payload)


def build_mission(mission_id, **overrides):
    payload = {
        "mission_id": mission_id,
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


def test_step_assigns_highest_priority_mission():
    router = MissionRouter()
    router.register_agent(build_agent("agent-1"))
    router.register_agent(build_agent("agent-2", capabilities={"lift"}, payload_kg=1000))
    router.submit_mission(build_mission("mission-low", priority=1))
    router.submit_mission(
        build_mission(
            "mission-high",
            priority=9,
            required_capabilities={"lift"},
            allowed_zones={"receiving", "line"},
            min_payload_kg=500,
        )
    )

    result = router.step()

    assert result.action == "assigned"
    assert result.mission_id == "mission-high"
    assert result.agent_id == "agent-2"
    assert router.get_mission("mission-high").status == MissionStatus.ASSIGNED


def test_step_uses_deterministic_tie_breaking():
    router = MissionRouter()
    router.register_agent(build_agent("agent-b", payload_kg=150, battery_pct=60))
    router.register_agent(build_agent("agent-a", payload_kg=150, battery_pct=60))
    router.submit_mission(build_mission("mission-1", min_payload_kg=100))

    result = router.step()

    assert result.agent_id == "agent-a"


def test_step_skips_blocked_high_priority_mission():
    router = MissionRouter()
    router.register_agent(build_agent("amr-1", capabilities={"tow"}))
    router.submit_mission(
        build_mission(
            "blocked",
            priority=20,
            required_capabilities={"lift"},
            min_payload_kg=500,
            allowed_zones={"receiving", "line"},
        )
    )
    router.submit_mission(build_mission("assignable", priority=10))

    result = router.step()

    assert result.action == "assigned"
    assert result.mission_id == "assignable"
    assert router.get_mission("blocked").status == MissionStatus.PENDING


def test_fail_agent_requeues_assigned_mission():
    router = MissionRouter()
    router.register_agent(build_agent("agent-1"))
    router.submit_mission(build_mission("mission-1"))
    router.step()

    agent = router.fail_agent("agent-1")
    mission = router.get_mission("mission-1")

    assert agent.state == AgentState.ERROR
    assert mission.status == MissionStatus.PENDING
    assert mission.assigned_agent_id is None


def test_event_log_contains_rejection_and_failure_reasons():
    router = MissionRouter()
    router.register_agent(build_agent("agent-1", capabilities={"tow"}, payload_kg=100))
    router.submit_mission(
        build_mission(
            "mission-1",
            required_capabilities={"lift"},
            min_payload_kg=500,
            allowed_zones={"receiving", "line"},
        )
    )

    noop_result = router.step()

    assert noop_result.action == "noop"
    rejection_events = [event for event in router.list_events() if event.kind == "agent_rejected"]
    assert rejection_events
    rejection_codes = [item["code"] for item in rejection_events[0].context["rejections"]]
    assert "missing_capabilities" in rejection_codes
    assert "payload_too_low" in rejection_codes

    router.submit_mission(build_mission("mission-2"))
    assign_result = router.step()
    router.fail_agent(assign_result.agent_id)

    event_kinds = [event.kind for event in router.list_events()]
    assert "agent_failed" in event_kinds
    assert "mission_requeued" in event_kinds
