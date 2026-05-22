from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from haulos.domain.models import Agent, Event, Mission
from haulos.router import ConflictError, MissionRouter, NotFoundError, RouterError
from haulos.schemas import CreateAgentRequest, CreateMissionRequest, StateSnapshot, StepResult

api_router = APIRouter()


def get_mission_router(request: Request) -> MissionRouter:
    return request.app.state.router


def _raise_http_error(exc: RouterError) -> None:
    if isinstance(exc, NotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConflictError):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@api_router.post("/agents", response_model=Agent, status_code=status.HTTP_201_CREATED)
def create_agent(
    payload: CreateAgentRequest,
    router: MissionRouter = Depends(get_mission_router),
) -> Agent:
    try:
        return router.register_agent(Agent(**payload.model_dump()))
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/missions", response_model=Mission, status_code=status.HTTP_201_CREATED)
def create_mission(
    payload: CreateMissionRequest,
    router: MissionRouter = Depends(get_mission_router),
) -> Mission:
    try:
        return router.submit_mission(Mission(**payload.model_dump()))
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/router/step", response_model=StepResult)
def step_router(router: MissionRouter = Depends(get_mission_router)) -> StepResult:
    try:
        return router.step()
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/missions/{mission_id}/start", response_model=Mission)
def start_mission(
    mission_id: str,
    router: MissionRouter = Depends(get_mission_router),
) -> Mission:
    try:
        return router.start_mission(mission_id)
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/missions/{mission_id}/complete", response_model=Mission)
def complete_mission(
    mission_id: str,
    router: MissionRouter = Depends(get_mission_router),
) -> Mission:
    try:
        return router.complete_mission(mission_id)
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/agents/{agent_id}/fail", response_model=Agent)
def fail_agent(
    agent_id: str,
    router: MissionRouter = Depends(get_mission_router),
) -> Agent:
    try:
        return router.fail_agent(agent_id)
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.post("/agents/{agent_id}/recover", response_model=Agent)
def recover_agent(
    agent_id: str,
    router: MissionRouter = Depends(get_mission_router),
) -> Agent:
    try:
        return router.recover_agent(agent_id)
    except RouterError as exc:
        _raise_http_error(exc)


@api_router.get("/state", response_model=StateSnapshot)
def get_state(router: MissionRouter = Depends(get_mission_router)) -> StateSnapshot:
    return StateSnapshot(agents=router.list_agents(), missions=router.list_missions())


@api_router.get("/events", response_model=list[Event])
def get_events(router: MissionRouter = Depends(get_mission_router)) -> list[Event]:
    return router.list_events()
