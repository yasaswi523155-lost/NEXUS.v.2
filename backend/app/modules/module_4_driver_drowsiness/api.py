from pydantic import BaseModel

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from backend.app.modules.module_4_driver_drowsiness.schemas import (
    CameraStart,
    DrowsinessConfigUpdate,
)


router = APIRouter(tags=["laptop-drowsiness"])


class DrowsinessSimulationInput(BaseModel):
    scenario: str | None = None


@router.get("/api/camera/status")
async def camera_status(request: Request):
    return request.app.state.runtime.snapshot()["camera"]


@router.get("/api/camera/devices")
async def camera_devices(request: Request):
    return {"devices": request.app.state.drowsiness.camera.list_devices()}


@router.post("/api/camera/start")
async def camera_start(request: Request, settings: CameraStart):
    return request.app.state.drowsiness.start_camera(settings.camera_index)


@router.post("/api/camera/stop")
async def camera_stop(request: Request):
    return request.app.state.drowsiness.stop_camera()


@router.get("/api/camera/frame")
async def camera_frame(request: Request):
    jpeg = request.app.state.drowsiness.camera.get_jpeg()
    if jpeg is None:
        raise HTTPException(status_code=404, detail="No camera frame available")
    return StreamingResponse(iter([jpeg]), media_type="image/jpeg")


@router.get("/api/modules/m4/status")
async def m4_status(request: Request):
    return request.app.state.drowsiness.status()


@router.get("/api/modules/m4/current")
async def m4_current(request: Request):
    return request.app.state.drowsiness.status()


@router.post("/api/modules/m4/config")
async def m4_config(request: Request, settings: DrowsinessConfigUpdate):
    return request.app.state.drowsiness.configure(settings.model_dump())


@router.post("/api/modules/m4/test-blink-alarm")
async def m4_test_blink(request: Request):
    return request.app.state.drowsiness.test_blink_alarm()


@router.post("/api/modules/m4/test-alarm")
async def m4_test_alarm(request: Request):
    return request.app.state.drowsiness.test_alarm()


@router.post("/api/modules/m4/stop-alarm")
async def m4_stop_alarm(request: Request):
    return request.app.state.drowsiness.stop_alarm()


@router.get("/api/drowsiness/status")
async def drowsiness_status(request: Request):
    return request.app.state.drowsiness.status()


@router.get("/api/drowsiness/history")
async def drowsiness_history(request: Request):
    return {"history": request.app.state.drowsiness.history()}


@router.post("/api/drowsiness/simulation")
async def drowsiness_simulation(
    request: Request,
    settings: DrowsinessSimulationInput,
):
    try:
        return request.app.state.drowsiness.set_simulated_status(
            settings.scenario
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/api/drowsiness/reset")
async def drowsiness_reset(request: Request):
    return request.app.state.drowsiness.reset_simulation()
