from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional, Set

from pydantic import BaseModel, Field

from haulos.domain.enums import AgentState, MissionStatus


class Mission(BaseModel):
    mission_id: str
    source: str
    destination: str
    load_type: str
    priority: int = Field(default=0, ge=0)
    required_capabilities: Set[str] = Field(default_factory=set)
    allowed_zones: Set[str] = Field(default_factory=set)
    min_payload_kg: float = Field(default=0.0, ge=0.0)
    status: MissionStatus = MissionStatus.PENDING
    assigned_agent_id: Optional[str] = None


class Agent(BaseModel):
    agent_id: str
    agent_type: str
    capabilities: Set[str] = Field(default_factory=set)
    zones: Set[str] = Field(default_factory=set)
    payload_kg: float = Field(ge=0.0)
    battery_pct: float = Field(ge=0.0, le=100.0)
    state: AgentState = AgentState.IDLE
    current_zone: str


class Event(BaseModel):
    ts: datetime
    kind: str
    entity_id: str
    message: str
    context: Dict[str, Any] = Field(default_factory=dict)
