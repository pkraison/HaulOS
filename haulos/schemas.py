from __future__ import annotations

from typing import List, Optional, Set

from pydantic import BaseModel, Field

from haulos.domain.enums import AgentState
from haulos.domain.models import Agent, Mission


class CreateAgentRequest(BaseModel):
    agent_id: str
    agent_type: str
    capabilities: Set[str] = Field(default_factory=set)
    zones: Set[str] = Field(default_factory=set)
    payload_kg: float = Field(ge=0.0)
    battery_pct: float = Field(ge=0.0, le=100.0)
    state: AgentState = AgentState.IDLE
    current_zone: str


class CreateMissionRequest(BaseModel):
    mission_id: str
    source: str
    destination: str
    load_type: str
    priority: int = Field(default=0, ge=0)
    required_capabilities: Set[str] = Field(default_factory=set)
    allowed_zones: Set[str] = Field(default_factory=set)
    min_payload_kg: float = Field(default=0.0, ge=0.0)


class StepResult(BaseModel):
    action: str
    mission_id: Optional[str] = None
    agent_id: Optional[str] = None
    reason: Optional[str] = None


class StateSnapshot(BaseModel):
    agents: List[Agent]
    missions: List[Mission]
