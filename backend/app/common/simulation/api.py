from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.app.common.simulation.sensor_generator import SCENARIOS


router = APIRouter(prefix="/api/simulation", tags=["laptop-simulation"])


class ScenarioInput(BaseModel):
    scenario: str


class SpeedInput(BaseModel):
    speed_hz: float = Field(ge=0.2, le=10.0)


class ManualInput(BaseModel):
    ultrasonic_cm: float = Field(ge=2.0, le=400.0)
    ldr_raw: int = Field(ge=0, le=4095)
    acceleration: dict = {"x": 0.0, "y": 0.0, "z": 1.0}
    gyroscope: dict = {"x": 0.0, "y": 0.0, "z": 0.0}


@router.get("/status")
async def simulation_status(request: Request):
    return {
        "status": request.app.state.simulation.status(),
        "scenarios": list(SCENARIOS) + ["RANDOM_MODE", "MANUAL_MODE"],
    }


@router.post("/start")
async def simulation_start(request: Request):
    return request.app.state.simulation.start()


@router.post("/stop")
async def simulation_stop(request: Request):
    return request.app.state.simulation.stop()


@router.post("/pause")
async def simulation_pause(request: Request):
    return request.app.state.simulation.pause()


@router.post("/resume")
async def simulation_resume(request: Request):
    return request.app.state.simulation.resume()


@router.post("/scenario")
async def simulation_scenario(request: Request, settings: ScenarioInput):
    try:
        return request.app.state.simulation.set_scenario(settings.scenario)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/manual")
async def simulation_manual(request: Request, settings: ManualInput):
    try:
        return request.app.state.simulation.set_manual(settings.model_dump())
    except (KeyError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/generate")
async def simulation_generate(request: Request):
    return request.app.state.simulation.generate()


@router.post("/reset")
async def simulation_reset(request: Request):
    return request.app.state.simulation.reset()


@router.post("/speed")
async def simulation_speed(request: Request, settings: SpeedInput):
    return request.app.state.simulation.set_speed(settings.speed_hz)
