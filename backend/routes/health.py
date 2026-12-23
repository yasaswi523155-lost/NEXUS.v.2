from fastapi import APIRouter, Request
from pydantic import BaseModel


router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: str
    database: str
    simulation_enabled: bool


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    database = request.app.state.database
    connected = database.check()
    from backend.core.config import get_settings

    return HealthResponse(
        status="ok" if connected else "error",
        database="connected" if connected else "disconnected",
        simulation_enabled=get_settings().simulation_enabled,
    )
