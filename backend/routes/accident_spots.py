from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.modules.accident_location import combined_risk, haversine_meters


router = APIRouter(prefix="/api/accident-spots", tags=["accident spots"])


class AccidentSpotInput(BaseModel):
    location_name: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    accident_count: int = Field(ge=0, default=0)
    risk_radius_meters: float = Field(gt=0, default=300)
    description: str = ""
    data_source: str = "LOCAL"


class AccidentAlertInput(BaseModel):
    accident_spot_id: int | None = None
    spot_name: str
    latitude: float | None = None
    longitude: float | None = None
    distance_meters: float | None = None
    risk_level: str
    zone_risk: str


def rows_to_spots(rows):
    names = [
        "id", "location_name", "latitude", "longitude", "risk_level",
        "accident_count", "risk_radius_meters", "last_updated", "description", "data_source",
    ]
    return [dict(zip(names, row)) for row in rows]


@router.get("")
async def list_spots(request: Request):
    rows = request.app.state.database.connection.execute(
        "SELECT id, location_name, latitude, longitude, risk_level, accident_count, risk_radius_meters, last_updated, description, data_source FROM accident_spots ORDER BY id"
    ).fetchall()
    return {"spots": rows_to_spots(rows)}


@router.get("/nearby")
async def nearby_spots(request: Request, latitude: float, longitude: float, radius_meters: float = 5000):
    rows = request.app.state.database.connection.execute(
        "SELECT id, location_name, latitude, longitude, risk_level, accident_count, risk_radius_meters, last_updated, description, data_source FROM accident_spots"
    ).fetchall()
    output = []
    for spot in rows_to_spots(rows):
        distance = haversine_meters(latitude, longitude, spot["latitude"], spot["longitude"])
        if distance <= radius_meters:
            spot["distance_meters"] = round(distance, 1)
            spot["current_risk"] = combined_risk(distance, spot["risk_level"])
            output.append(spot)
    output.sort(key=lambda item: item["distance_meters"])
    return {"spots": output}


@router.get("/nearest")
async def nearest_spot(request: Request, latitude: float, longitude: float):
    rows = request.app.state.database.connection.execute(
        "SELECT id, location_name, latitude, longitude, risk_level, accident_count, risk_radius_meters, last_updated, description, data_source FROM accident_spots"
    ).fetchall()
    nearest = None
    for spot in rows_to_spots(rows):
        distance = haversine_meters(latitude, longitude, spot["latitude"], spot["longitude"])
        if nearest is None or distance < nearest["distance_meters"]:
            spot["distance_meters"] = round(distance, 1)
            spot["current_risk"] = combined_risk(distance, spot["risk_level"])
            nearest = spot
    if nearest is None:
        raise HTTPException(status_code=404, detail="No accident spots configured")
    return {"spot": nearest}


@router.get("/risk")
async def current_risk(request: Request, latitude: float, longitude: float):
    nearest_response = await nearest_spot(request, latitude, longitude)
    spot = nearest_response["spot"]
    return {"risk_level": spot["current_risk"], "distance_meters": spot["distance_meters"], "spot": spot}


@router.post("")
async def add_spot(request: Request, payload: AccidentSpotInput):
    now = datetime.now(timezone.utc).isoformat()
    connection = request.app.state.database.connection
    cursor = connection.execute(
        """INSERT INTO accident_spots
           (location_name, latitude, longitude, risk_level, accident_count, risk_radius_meters, last_updated, description, data_source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (payload.location_name, payload.latitude, payload.longitude, payload.risk_level, payload.accident_count,
         payload.risk_radius_meters, now, payload.description, payload.data_source),
    )
    connection.commit()
    return {"id": cursor.lastrowid, "status": "created"}


@router.put("/{spot_id}")
async def update_spot(request: Request, spot_id: int, payload: AccidentSpotInput):
    connection = request.app.state.database.connection
    exists = connection.execute("SELECT 1 FROM accident_spots WHERE id = ?", (spot_id,)).fetchone()
    if not exists:
        raise HTTPException(status_code=404, detail="Accident spot not found")
    now = datetime.now(timezone.utc).isoformat()
    connection.execute(
        """UPDATE accident_spots SET location_name=?, latitude=?, longitude=?, risk_level=?, accident_count=?,
           risk_radius_meters=?, last_updated=?, description=?, data_source=? WHERE id=?""",
        (payload.location_name, payload.latitude, payload.longitude, payload.risk_level, payload.accident_count,
         payload.risk_radius_meters, now, payload.description, payload.data_source, spot_id),
    )
    connection.commit()
    return {"id": spot_id, "status": "updated"}


@router.get("/alerts/history")
async def alert_history(request: Request, limit: int = 100):
    rows = request.app.state.database.connection.execute(
        """SELECT id, accident_spot_id, spot_name, latitude, longitude, distance_meters, risk_level,
                  zone_risk, acknowledged, timestamp FROM accident_alert_history
           ORDER BY id DESC LIMIT ?""",
        (min(limit, 500),),
    ).fetchall()
    names = ["id", "accident_spot_id", "spot_name", "latitude", "longitude", "distance_meters", "risk_level", "zone_risk", "acknowledged", "timestamp"]
    return {"alerts": [dict(zip(names, row)) for row in rows]}


@router.post("/alerts")
async def record_alert(request: Request, payload: AccidentAlertInput):
    connection = request.app.state.database.connection
    now = datetime.now(timezone.utc).isoformat()
    cursor = connection.execute(
        """INSERT INTO accident_alert_history
           (accident_spot_id, spot_name, latitude, longitude, distance_meters, risk_level, zone_risk, acknowledged, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)""",
        (payload.accident_spot_id, payload.spot_name, payload.latitude, payload.longitude,
         payload.distance_meters, payload.risk_level, payload.zone_risk, now),
    )
    connection.commit()
    return {"id": cursor.lastrowid, "status": "recorded"}
