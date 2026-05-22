from __future__ import annotations

from fastapi import FastAPI

from haulos.api import api_router
from haulos.router import MissionRouter


def create_app() -> FastAPI:
    app = FastAPI(title="HaulOS Mission Router MVP")
    app.state.router = MissionRouter()
    app.include_router(api_router)
    return app


app = create_app()
