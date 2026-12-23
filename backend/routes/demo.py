from fastapi import APIRouter, HTTPException, Request


router = APIRouter(prefix="/api/demo", tags=["demo"])
module_router = APIRouter(tags=["demo"])


@module_router.get("/api/monitoring/status")
async def module_monitoring_status(request: Request):
    return request.app.state.simulation.demo_status()


@module_router.get("/api/driver/status")
async def module_driver_status(request: Request):
    state = request.app.state.simulation.demo_status()
    if state["camera"]["status"] == "LIVE_CAMERA":
        return state["drowsiness"]
    return {
        "status": state["demo"]["driver_status"],
        "simulated": True,
        "alarm_active": False,
    }


@module_router.get("/api/sensors")
async def module_sensors(request: Request):
    state = request.app.state.simulation.demo_status()
    return {"source": state["sensor"].get("source", "NO DATA"), "values": state["sensor"]}


@module_router.get("/api/risk")
async def module_risk(request: Request):
    state = request.app.state.simulation.demo_status()
    return {**state["demo"]["risk"], "simulated": True}


@module_router.get("/api/ai-modules")
async def module_ai_modules(request: Request):
    state = request.app.state.simulation.demo_status()
    active = state["simulation"]["running"]
    return [
        {"name": name, "status": "SIMULATED ACTIVE" if active else "DEMO READY", "simulated": True}
        for name in (
            "Drowsiness detection", "Blink detection", "Road objects",
            "People and animals", "Accident risk", "Collision warning",
        )
    ]


@module_router.get("/api/people-animals")
async def module_people_animals(request: Request):
    state = request.app.state.simulation.demo_status()
    return {"source": "SIMULATED DETECTIONS", "objects": state["demo"]["objects"]}


@module_router.get("/api/history")
async def module_history(request: Request):
    return request.app.state.simulation.demo_status()["demo"]["history"]


@router.get("/state")
async def demo_state(request: Request):
    return request.app.state.simulation.demo_status()


@router.get("/monitoring/status")
async def monitoring_status(request: Request):
    return request.app.state.simulation.demo_status()


@router.get("/driver/status")
async def driver_status(request: Request):
    state = request.app.state.simulation.demo_status()
    if state["camera"]["status"] == "LIVE_CAMERA":
        return state["drowsiness"]
    return {
        "status": state["demo"]["driver_status"],
        "simulated": True,
        "alarm_active": False,
    }


@router.get("/sensors")
async def demo_sensors(request: Request):
    state = request.app.state.simulation.demo_status()
    return {"source": state["sensor"].get("source", "NO DATA"), "values": state["sensor"]}


@router.get("/risk")
async def demo_risk(request: Request):
    state = request.app.state.simulation.demo_status()
    return {**state["demo"]["risk"], "simulated": True}


@router.get("/ai-modules")
async def demo_ai_modules(request: Request):
    state = request.app.state.simulation.demo_status()
    active = state["simulation"]["running"]
    return [
        {"name": name, "status": "SIMULATED ACTIVE" if active else "DEMO READY", "simulated": True}
        for name in (
            "Drowsiness detection", "Blink detection", "Road objects",
            "People and animals", "Accident risk", "Collision warning",
        )
    ]


@router.get("/people-animals")
async def demo_people_animals(request: Request):
    state = request.app.state.simulation.demo_status()
    return {"source": "SIMULATED DETECTIONS", "objects": state["demo"]["objects"]}


@router.get("/history")
async def demo_history(request: Request):
    return request.app.state.simulation.demo_status()["demo"]["history"]


@router.post("/start")
async def demo_start(request: Request):
    return request.app.state.simulation.start()


@router.post("/pause")
async def demo_pause(request: Request):
    return request.app.state.simulation.pause()


@router.post("/resume")
async def demo_resume(request: Request):
    return request.app.state.simulation.resume()


@router.post("/reset")
async def demo_reset(request: Request):
    return request.app.state.simulation.reset()


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_demo_alert(request: Request, alert_id: int):
    try:
        return request.app.state.simulation.set_demo_alert_status(alert_id, "ACKNOWLEDGED")
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/alerts/{alert_id}/resolve")
async def resolve_demo_alert(request: Request, alert_id: int):
    try:
        return request.app.state.simulation.set_demo_alert_status(alert_id, "RESOLVED")
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
