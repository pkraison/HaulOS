from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from haulos.domain.enums import AgentState, MissionStatus
from haulos.domain.models import Agent, Event, Mission
from haulos.policy import PolicyDecision, check_admissibility
from haulos.schemas import StepResult


class RouterError(Exception):
    pass


class NotFoundError(RouterError):
    pass


class ConflictError(RouterError):
    pass


class MissionRouter:
    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {}
        self._missions: Dict[str, Mission] = {}
        self._events: List[Event] = []
        self._mission_order: Dict[str, int] = {}
        self._submission_counter = 0

    def register_agent(self, agent: Agent) -> Agent:
        if agent.agent_id in self._agents:
            raise ConflictError("agent %s already exists" % agent.agent_id)

        self._agents[agent.agent_id] = agent.model_copy(deep=True)
        self._log_event(
            kind="agent_registered",
            entity_id=agent.agent_id,
            message="Agent registered",
            context={"agent_type": agent.agent_type},
        )
        return self.get_agent(agent.agent_id)

    def submit_mission(self, mission: Mission) -> Mission:
        if mission.mission_id in self._missions:
            raise ConflictError("mission %s already exists" % mission.mission_id)

        mission_copy = mission.model_copy(update={"status": MissionStatus.PENDING, "assigned_agent_id": None}, deep=True)
        self._missions[mission.mission_id] = mission_copy
        self._mission_order[mission.mission_id] = self._submission_counter
        self._submission_counter += 1
        self._log_event(
            kind="mission_submitted",
            entity_id=mission.mission_id,
            message="Mission submitted",
            context={"priority": mission.priority},
        )
        return self.get_mission(mission.mission_id)

    def step(self) -> StepResult:
        pending_missions = self._pending_missions()
        if not pending_missions:
            self._log_event(
                kind="router_noop",
                entity_id="router",
                message="No pending missions available",
                context={"reason": "no_pending_missions"},
            )
            return StepResult(action="noop", reason="no_pending_missions")

        for mission in pending_missions:
            admissible_agents = self._admissible_agents_for_mission(mission)
            if not admissible_agents:
                self._log_event(
                    kind="mission_unassigned",
                    entity_id=mission.mission_id,
                    message="Mission has no admissible agents",
                    context={"reason": "no_admissible_agents"},
                )
                continue

            _, selected_agent = min(
                admissible_agents,
                key=lambda item: self._score_agent(mission=item[0], agent=item[1]),
            )
            selected_agent.state = AgentState.BUSY
            mission.status = MissionStatus.ASSIGNED
            mission.assigned_agent_id = selected_agent.agent_id
            self._log_event(
                kind="mission_assigned",
                entity_id=mission.mission_id,
                message="Mission assigned to agent",
                context={"agent_id": selected_agent.agent_id},
            )
            return StepResult(
                action="assigned",
                mission_id=mission.mission_id,
                agent_id=selected_agent.agent_id,
            )

        self._log_event(
            kind="router_noop",
            entity_id="router",
            message="No assignable mission found",
            context={"reason": "no_assignable_mission"},
        )
        return StepResult(action="noop", reason="no_assignable_mission")

    def start_mission(self, mission_id: str) -> Mission:
        mission = self.get_mission(mission_id)
        if mission.status != MissionStatus.ASSIGNED:
            raise ConflictError("mission %s is not assigned" % mission_id)

        mission.status = MissionStatus.IN_PROGRESS
        self._log_event(
            kind="mission_started",
            entity_id=mission_id,
            message="Mission started",
            context={"agent_id": mission.assigned_agent_id},
        )
        return mission.model_copy(deep=True)

    def complete_mission(self, mission_id: str) -> Mission:
        mission = self.get_mission(mission_id)
        if mission.status not in (MissionStatus.ASSIGNED, MissionStatus.IN_PROGRESS):
            raise ConflictError("mission %s cannot be completed from status %s" % (mission_id, mission.status))

        mission.status = MissionStatus.COMPLETED
        agent_id = mission.assigned_agent_id
        if agent_id is not None and agent_id in self._agents:
            agent = self._agents[agent_id]
            if agent.state != AgentState.ERROR:
                agent.state = AgentState.IDLE
        self._log_event(
            kind="mission_completed",
            entity_id=mission_id,
            message="Mission completed",
            context={"agent_id": agent_id},
        )
        return mission.model_copy(deep=True)

    def fail_agent(self, agent_id: str) -> Agent:
        agent = self.get_agent(agent_id)
        agent.state = AgentState.ERROR
        self._log_event(
            kind="agent_failed",
            entity_id=agent_id,
            message="Agent entered error state",
            context={},
        )

        for mission in self._missions.values():
            if mission.assigned_agent_id != agent_id:
                continue
            if mission.status not in (MissionStatus.ASSIGNED, MissionStatus.IN_PROGRESS):
                continue
            mission.status = MissionStatus.PENDING
            mission.assigned_agent_id = None
            self._log_event(
                kind="mission_requeued",
                entity_id=mission.mission_id,
                message="Mission requeued after agent failure",
                context={"agent_id": agent_id},
            )

        return agent.model_copy(deep=True)

    def recover_agent(self, agent_id: str) -> Agent:
        agent = self.get_agent(agent_id)
        if agent.state != AgentState.ERROR:
            raise ConflictError("agent %s is not in error state" % agent_id)

        agent.state = AgentState.IDLE
        self._log_event(
            kind="agent_recovered",
            entity_id=agent_id,
            message="Agent recovered to idle state",
            context={},
        )
        return agent.model_copy(deep=True)

    def get_agent(self, agent_id: str) -> Agent:
        agent = self._agents.get(agent_id)
        if agent is None:
            raise NotFoundError("agent %s not found" % agent_id)
        return agent

    def get_mission(self, mission_id: str) -> Mission:
        mission = self._missions.get(mission_id)
        if mission is None:
            raise NotFoundError("mission %s not found" % mission_id)
        return mission

    def list_agents(self) -> List[Agent]:
        return [self._agents[agent_id].model_copy(deep=True) for agent_id in sorted(self._agents)]

    def list_missions(self) -> List[Mission]:
        ordered_ids = sorted(self._missions, key=lambda mission_id: self._mission_order[mission_id])
        return [self._missions[mission_id].model_copy(deep=True) for mission_id in ordered_ids]

    def list_events(self) -> List[Event]:
        return [event.model_copy(deep=True) for event in self._events]

    def _pending_missions(self) -> List[Mission]:
        pending = [mission for mission in self._missions.values() if mission.status == MissionStatus.PENDING]
        return sorted(
            pending,
            key=lambda mission: (-mission.priority, self._mission_order[mission.mission_id]),
        )

    def _admissible_agents_for_mission(self, mission: Mission) -> List[Tuple[Mission, Agent]]:
        admissible = []
        for agent in self._agents.values():
            decision = check_admissibility(mission, agent)
            if not decision.admissible:
                self._log_rejections(mission.mission_id, agent.agent_id, decision)
                continue
            admissible.append((mission, agent))
        return admissible

    def _log_rejections(self, mission_id: str, agent_id: str, decision: PolicyDecision) -> None:
        self._log_event(
            kind="agent_rejected",
            entity_id=mission_id,
            message="Agent rejected for mission",
            context={
                "agent_id": agent_id,
                "rejections": [rejection.model_dump() for rejection in decision.rejections],
            },
        )

    def _score_agent(self, mission: Mission, agent: Agent) -> Tuple[float, float, str]:
        payload_surplus = agent.payload_kg - mission.min_payload_kg
        return (payload_surplus, -agent.battery_pct, agent.agent_id)

    def _log_event(
        self,
        kind: str,
        entity_id: str,
        message: str,
        context: Optional[dict] = None,
    ) -> None:
        self._events.append(
            Event(
                ts=datetime.now(timezone.utc),
                kind=kind,
                entity_id=entity_id,
                message=message,
                context=context or {},
            )
        )
