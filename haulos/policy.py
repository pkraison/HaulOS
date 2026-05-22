from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from haulos.domain.enums import AgentState
from haulos.domain.models import Agent, Mission

DEFAULT_MIN_BATTERY_PCT = 20.0


class PolicyRejection(BaseModel):
    code: str
    message: str


class PolicyDecision(BaseModel):
    admissible: bool
    rejections: List[PolicyRejection] = Field(default_factory=list)


def check_admissibility(
    mission: Mission,
    agent: Agent,
    min_battery_pct: float = DEFAULT_MIN_BATTERY_PCT,
) -> PolicyDecision:
    rejections = []

    if agent.state != AgentState.IDLE:
        rejections.append(
            PolicyRejection(
                code="agent_not_idle",
                message="agent must be idle to receive a mission",
            )
        )

    missing_capabilities = sorted(mission.required_capabilities - agent.capabilities)
    if missing_capabilities:
        rejections.append(
            PolicyRejection(
                code="missing_capabilities",
                message="agent is missing required capabilities: %s"
                % ", ".join(missing_capabilities),
            )
        )

    if mission.allowed_zones and not mission.allowed_zones.issubset(agent.zones):
        missing_zones = sorted(mission.allowed_zones - agent.zones)
        rejections.append(
            PolicyRejection(
                code="zone_incompatible",
                message="agent does not cover required zones: %s"
                % ", ".join(missing_zones),
            )
        )

    if agent.payload_kg < mission.min_payload_kg:
        rejections.append(
            PolicyRejection(
                code="payload_too_low",
                message="agent payload %.1fkg is below required %.1fkg"
                % (agent.payload_kg, mission.min_payload_kg),
            )
        )

    if agent.battery_pct < min_battery_pct:
        rejections.append(
            PolicyRejection(
                code="battery_below_threshold",
                message="agent battery %.1f%% is below %.1f%%"
                % (agent.battery_pct, min_battery_pct),
            )
        )

    return PolicyDecision(admissible=not rejections, rejections=rejections)
