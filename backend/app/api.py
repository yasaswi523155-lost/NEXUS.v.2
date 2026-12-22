import json

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend.app.modules.module_1_low_visibility.service import assess_low_visibility
from backend.app.modules.module_2_night_vehicle_detection.service import vehicle_status
from backend.app.modules.module_3_accident_risk_estimation.service import estimate_risk
from backend.app.modules.module_6_people_animals_detection.service import people_animals_status


router = APIRouter(tags=["laptop-system"])


class ManualBlinkInput(BaseModel):
    enabled: bool


class PrivacyInput(BaseModel):
    retention_hours: int = Field(default=24, ge=1, le=720)


class VolumeInput(BaseModel):
    volume: float = Field(default=0.7, ge=0.0, le=1.0)


@router.get("/api/system/status")
async def system_status(request: Request):
    snapshot = request.app.state.runtime.snapshot()
    m1 = assess_low_visibility(snapshot["sensor"])
    m3 = estimate_risk(snapshot["sensor"], snapshot["drowsiness"])
    return {
        "mode": "LAPTOP_SIMULATION",
        "camera": snapshot["camera"],
        "drowsiness": snapshot["drowsiness"],
        "simulation": snapshot["simulation"],
        "sensor": snapshot["sensor"],
        "risk": m3,
        "m1": m1,
        "m2": vehicle_status(),
        "m4": snapshot["drowsiness"],
        "m5": request.app.state.privacy.status(),
        "m6": people_animals_status(),
        "events": snapshot["events"],
    }


@router.get("/api/safety/context")
async def safety_context(request: Request):
    snapshot = request.app.state.runtime.snapshot()
    connection = request.app.state.database.connection
    sensor_is_simulated = snapshot["sensor"].get("source") == "SIMULATED_SENSOR"
    risk_row = connection.execute(
        """SELECT timestamp, category, reasons, sensor_snapshot
           FROM risk_assessments ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    if risk_row is None:
        recorded_risk = {
            "timestamp": None,
            "category": "UNKNOWN",
            "reasons": ["No validated sensor reading has been received."],
            "sensor_snapshot": {},
        }
    else:
        recorded_risk = {
            "timestamp": risk_row[0],
            "category": risk_row[1],
            "reasons": json.loads(risk_row[2]),
            "sensor_snapshot": json.loads(risk_row[3]),
        }
    alerts = connection.execute(
        """SELECT id, category, severity, title, message, timestamp
           FROM alerts WHERE acknowledged = 0 ORDER BY id DESC LIMIT 50"""
    ).fetchall()
    serial_bridge = getattr(request.app.state, "serial_bridge", None)
    mock_hardware = getattr(request.app.state, "mock_hardware", None)
    return {
        "mode": snapshot["mode"],
        "simulation": snapshot["simulation"],
        "camera": snapshot["camera"],
        "drowsiness": snapshot["drowsiness"],
        "drowsiness_simulated": request.app.state.drowsiness.processor.is_simulated,
        "sensor": snapshot["sensor"],
        "demo": snapshot["demo"],
        "events": snapshot["events"],
        "modules": {
            "M1": assess_low_visibility(snapshot["sensor"]),
            "M2": vehicle_status(),
            "M3": estimate_risk(snapshot["sensor"], snapshot["drowsiness"]),
            "M4": snapshot["drowsiness"],
            "M5": request.app.state.privacy.status(),
            "M6": people_animals_status(),
        },
        "recorded_risk": recorded_risk,
        "alerts": [
            {
                "id": row[0],
                "category": row[1],
                "severity": row[2],
                "title": row[3],
                "message": row[4],
                "timestamp": row[5],
            }
            for row in alerts
        ],
        "weather": {"status": "NOT_REQUESTED"},
        "traffic": {
            "status": "SIMULATED" if sensor_is_simulated else "NOT_MEASURED",
            "speed_kmh": snapshot["demo"].get("speed_kmh") if sensor_is_simulated else None,
        },
        "hardware_serial": serial_bridge.status() if serial_bridge is not None else {
            "state": "DISABLED",
            "port": None,
            "detail": "Serial bridge is disabled.",
            "last_packet_at": None,
        },
        "mock_hardware": mock_hardware.status() if mock_hardware is not None else {
            "state": "DISABLED",
            "detail": "Mock hardware is disabled.",
            "last_packet_at": None,
        },
    }


@router.get("/api/dashboard/overview")
async def dashboard_overview(request: Request):
    snapshot = request.app.state.runtime.snapshot()
    demo = snapshot["demo"]
    return {
        "mode": "DEMO MODE",
        "sessions": 1 if snapshot["simulation"]["running"] else 0,
        "drowsiness_alerts": snapshot["drowsiness"]["drowsiness_alert_count"],
        "blinks": snapshot["drowsiness"]["blink_count"],
        "driver_status": (
            snapshot["drowsiness"]["status"]
            if snapshot["drowsiness"]["camera_connected"]
            else demo["driver_status"]
        ),
        "road_risk": demo["risk"],
        "camera_status": snapshot["camera"]["status"],
        "sensor_status": snapshot["sensor"].get("source", "NOT CONNECTED"),
        "active_modules": 3 if snapshot["simulation"]["running"] else 0,
        "alerts": len(demo["alerts"]),
        "recent_events": demo["history"][-5:],
    }


@router.get("/api/health")
async def api_health(request: Request):
    return {
        "status": "ok",
        "database": "connected",
        "mode": "LAPTOP_SIMULATION",
        "simulation_enabled": request.app.state.simulation.status()["running"],
    }


@router.post("/api/modules/m4/manual-blink")
async def manual_blink(request: Request, settings: ManualBlinkInput):
    return request.app.state.drowsiness.set_manual_blink_test(settings.enabled)


@router.post("/api/modules/m4/volume")
async def alarm_volume(request: Request, settings: VolumeInput):
    actual = request.app.state.drowsiness.alarm.set_volume(settings.volume)
    return {"volume": actual}


@router.post("/api/privacy/config")
async def privacy_config(request: Request, settings: PrivacyInput):
    return request.app.state.privacy.configure(settings.retention_hours)


@router.post("/api/privacy/delete")
async def privacy_delete(request: Request):
    return request.app.state.privacy.delete_metadata(request.app.state.runtime)
