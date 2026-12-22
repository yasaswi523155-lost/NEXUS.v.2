import json
import math
import csv

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


router = APIRouter(prefix="/api/intelligence", tags=["intelligent-modules"])
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_FILE = PROJECT_ROOT / "ml" / "artifacts" / "model.joblib"
METRICS_FILE = PROJECT_ROOT / "ml" / "artifacts" / "metrics.json"
DEMO_CSV = PROJECT_ROOT / "ml" / "data" / "demo_accidents.csv"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class CrashSuspectInput(BaseModel):
    vehicle_id: str = Field(default="VEHICLE_001", min_length=1, max_length=64)
    acceleration_g: float | None = Field(default=None, ge=0.0, le=32.0)
    gyroscope_dps: float | None = Field(default=None, ge=0.0, le=500.0)
    vibration: bool | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    source: str = "SIMULATED"
    countdown_seconds: int = Field(default=10, ge=3, le=60)


class GpsInput(BaseModel):
    vehicle_id: str = Field(default="VEHICLE_001", min_length=1, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    speed_kmh: float | None = Field(default=None, ge=0.0, le=500.0)
    accuracy_m: float | None = Field(default=None, ge=0.0)
    source: str = "GPS"


class RiskInput(BaseModel):
    vehicle_id: str = Field(default="VEHICLE_001", min_length=1, max_length=64)
    vehicle_speed: float | None = Field(default=None, ge=0.0, le=500.0)
    weather: str = "Fine"
    hour: int = Field(default=12, ge=0, le=23)
    road_type: str = "Single carriageway"
    road_condition: str = "Dry"
    hotspot_distance_km: float | None = Field(default=None, ge=0.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class ContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=3, max_length=32)
    enabled: bool = True


class NotificationInput(BaseModel):
    incident_id: str = Field(min_length=1, max_length=128)
    vehicle_id: str = Field(default="VEHICLE_001", min_length=1, max_length=64)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class WeatherGpsInput(BaseModel):
    vehicle_id: str = Field(default="VEHICLE_001", min_length=1, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)


@router.get("/e1/status")
async def crash_status(request: Request):
    state = request.app.state.runtime.snapshot()["crash_confirmation"]
    if state["status"] == "Suspected Accident" and state["suspected_at"]:
        started = datetime.fromisoformat(state["suspected_at"])
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()
        remaining = max(0, int(state["countdown_seconds"] - elapsed))
        state = {**state, "countdown_remaining": remaining}
    else:
        state = {**state, "countdown_remaining": 0}
    return {"status": state}


@router.post("/e1/suspect")
async def suspect_crash(request: Request, reading: CrashSuspectInput):
    acceleration_trigger = reading.acceleration_g is not None and reading.acceleration_g >= 2.5
    gyroscope_trigger = reading.gyroscope_dps is not None and reading.gyroscope_dps >= 180
    vibration_trigger = bool(reading.vibration)
    if sum((acceleration_trigger, gyroscope_trigger, vibration_trigger)) < 2:
        return {
            "status": "NORMAL",
            "reason": "Multiple sensor conditions were not exceeded.",
            "acceleration_trigger": acceleration_trigger,
            "gyroscope_trigger": gyroscope_trigger,
            "vibration_trigger": vibration_trigger,
        }

    incident_id = f"{reading.vehicle_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    now = utc_now()
    state = {
        "status": "Suspected Accident",
        "incident_id": incident_id,
        "suspected_at": now,
        "countdown_seconds": reading.countdown_seconds,
        "cancelled_at": None,
        "confirmed_at": None,
        "source": reading.source,
        "details": {
            "vehicle_id": reading.vehicle_id,
            "acceleration_g": reading.acceleration_g,
            "gyroscope_dps": reading.gyroscope_dps,
            "vibration": reading.vibration,
        },
    }
    request.app.state.runtime.update("crash_confirmation", state)
    connection = request.app.state.database.connection
    connection.execute(
        """INSERT OR IGNORE INTO accident_confirmations
           (incident_id, vehicle_id, status, acceleration_g, gyroscope_dps, vibration,
            suspected_at, latitude, longitude, details)
           VALUES (?, ?, 'Suspected Accident', ?, ?, ?, ?, ?, ?, ?)""",
        (incident_id, reading.vehicle_id, reading.acceleration_g, reading.gyroscope_dps,
         int(bool(reading.vibration)), now, reading.latitude, reading.longitude, json.dumps(state["details"])),
    )
    connection.commit()
    request.app.state.runtime.add_event("suspected_accident", {"incident_id": incident_id}, reading.source)
    return {"status": state, "countdown_remaining": reading.countdown_seconds}


@router.post("/e1/cancel")
async def cancel_crash(request: Request):
    state = request.app.state.runtime.snapshot()["crash_confirmation"]
    if state["status"] != "Suspected Accident":
        raise HTTPException(status_code=409, detail="No suspected accident is active")
    now = utc_now()
    updated = {**state, "status": "Cancelled Alert", "cancelled_at": now}
    request.app.state.runtime.update("crash_confirmation", updated)
    connection = request.app.state.database.connection
    connection.execute(
        "UPDATE accident_confirmations SET status='Cancelled Alert', cancelled_at=? WHERE incident_id=?",
        (now, state["incident_id"]),
    )
    connection.commit()
    request.app.state.runtime.add_event("cancelled_accident_alert", {"incident_id": state["incident_id"]}, "operator")
    return {"status": updated}


@router.post("/e1/confirm")
async def confirm_crash(request: Request):
    state = request.app.state.runtime.snapshot()["crash_confirmation"]
    if state["status"] != "Suspected Accident":
        raise HTTPException(status_code=409, detail="No suspected accident is active")
    now = utc_now()
    updated = {**state, "status": "Confirmed Accident", "confirmed_at": now}
    request.app.state.runtime.update("crash_confirmation", updated)
    connection = request.app.state.database.connection
    connection.execute(
        "UPDATE accident_confirmations SET status='Confirmed Accident', confirmed_at=? WHERE incident_id=?",
        (now, state["incident_id"]),
    )
    connection.execute(
        """INSERT INTO alerts
           (device_id, category, severity, title, message, acknowledged, timestamp)
           VALUES (?, 'confirmed_accident', 'critical', 'Confirmed accident',
                   'Accident confirmation countdown completed.', 0, ?)""",
        (state["details"].get("vehicle_id"), now),
    )
    connection.commit()
    request.app.state.runtime.add_event("confirmed_accident", {"incident_id": state["incident_id"]}, "operator")
    return {"status": updated}


@router.get("/e1/history")
async def crash_history(request: Request):
    rows = request.app.state.database.connection.execute(
        """SELECT incident_id, vehicle_id, status, suspected_at, confirmed_at, cancelled_at,
                  latitude, longitude FROM accident_confirmations ORDER BY id DESC LIMIT 100"""
    ).fetchall()
    return [
        {"incident_id": r[0], "vehicle_id": r[1], "status": r[2], "suspected_at": r[3],
         "confirmed_at": r[4], "cancelled_at": r[5], "latitude": r[6], "longitude": r[7]}
        for r in rows
    ]


@router.post("/e2/build")
async def build_hotspots(request: Request):
    if not DEMO_CSV.exists():
        return {"status": "DATASET_NOT_AVAILABLE", "hotspots": [], "source": "No historical dataset is configured"}
    records = []
    with DEMO_CSV.open("r", encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if not {"latitude", "longitude", "severe"}.issubset(set(reader.fieldnames or [])):
            raise HTTPException(status_code=422, detail="Configured dataset lacks latitude, longitude, or severe")
        for row in reader:
            try:
                records.append({
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                    "severe": int(float(row["severe"])),
                })
            except (TypeError, ValueError):
                continue
    if len(records) < 5:
        return {"status": "DATASET_INSUFFICIENT", "hotspots": []}
    k = min(5, len(records))
    ordered = sorted(records, key=lambda row: (row["longitude"], row["latitude"]))
    centroids = [
        (ordered[int(index * len(ordered) / k)]["latitude"],
         ordered[int(index * len(ordered) / k)]["longitude"])
        for index in range(k)
    ]
    assignments = [0] * len(records)
    for _ in range(30):
        changed = False
        for index, record in enumerate(records):
            distances = [
                (record["latitude"] - latitude) ** 2 + (record["longitude"] - longitude) ** 2
                for latitude, longitude in centroids
            ]
            cluster_id = min(range(k), key=lambda candidate: distances[candidate])
            if assignments[index] != cluster_id:
                assignments[index] = cluster_id
                changed = True
        updated = []
        for cluster_id in range(k):
            members = [record for index, record in enumerate(records) if assignments[index] == cluster_id]
            if members:
                updated.append((
                    sum(record["latitude"] for record in members) / len(members),
                    sum(record["longitude"] for record in members) / len(members),
                ))
            else:
                updated.append(centroids[cluster_id])
        centroids = updated
        if not changed:
            break
    rows = []
    for cluster_id in range(k):
        group = [record for index, record in enumerate(records) if assignments[index] == cluster_id]
        if not group:
            continue
        severe_count = sum(record["severe"] for record in group)
        count = len(group)
        ratio = severe_count / count
        category = "High" if ratio >= 0.55 else "Medium" if ratio >= 0.35 else "Lower"
        latitude = round(sum(record["latitude"] for record in group) / count, 6)
        longitude = round(sum(record["longitude"] for record in group) / count, 6)
        name = f"Demonstration hotspot {cluster_id + 1}"
        rows.append({
            "name": name,
            "latitude": latitude,
            "longitude": longitude,
            "accident_count": count,
            "severe_count": severe_count,
            "severity_ratio": round(ratio, 4),
            "risk_category": category,
        })
    connection = request.app.state.database.connection
    connection.execute("DELETE FROM accident_hotspots")
    now = utc_now()
    for row in rows:
        connection.execute(
            """INSERT INTO accident_hotspots
               (name, latitude, longitude, accident_count, severe_count, severity_ratio,
                risk_category, data_source, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'DEMONSTRATION DATASET', ?)""",
            (row["name"], row["latitude"], row["longitude"], row["accident_count"],
             row["severe_count"], row["severity_ratio"], row["risk_category"], now),
        )
    connection.commit()
    return {"status": "DEMO HOTSPOTS BUILT", "source": "DEMONSTRATION DATASET",
            "note": "Rows are invented demo records, not real accident locations.",
            "hotspots": sorted(rows, key=lambda item: item["severity_ratio"], reverse=True)}


@router.get("/e2/hotspots")
async def list_hotspots(request: Request):
    rows = request.app.state.database.connection.execute(
        """SELECT id, name, latitude, longitude, accident_count, severe_count,
                  severity_ratio, risk_category, data_source, updated_at
           FROM accident_hotspots ORDER BY severity_ratio DESC, accident_count DESC"""
    ).fetchall()
    return {"status": "AVAILABLE" if rows else "NO_HISTORICAL_DATA",
            "hotspots": [
                {"id": r[0], "name": r[1], "latitude": r[2], "longitude": r[3],
                 "accident_count": r[4], "severe_count": r[5], "severity_ratio": r[6],
                 "risk_category": r[7], "data_source": r[8], "updated_at": r[9]}
                for r in rows
            ]}


@router.get("/e3/status")
async def prediction_status(request: Request):
    trained = MODEL_FILE.exists() and METRICS_FILE.exists()
    metrics = json.loads(METRICS_FILE.read_text()) if METRICS_FILE.exists() else None
    return {"status": "TRAINED" if trained else "NOT_TRAINED",
            "model": "Random Forest" if trained else None,
            "metrics": metrics,
            "requirements": None if trained else [
                "Provide a documented accident-risk CSV.",
                "Map categorical and numeric features.",
                "Run python -m ml.train <csv-path>.",
            ]}


@router.post("/e3/predict")
async def predict_risk(request: Request, values: RiskInput):
    timestamp = utc_now()
    model_status = "NOT_TRAINED"
    probability = None
    risk_level = "UNKNOWN"
    factors = ["No verified trained model is available."]
    if MODEL_FILE.exists():
        try:
            import joblib
            import pandas as pd
            bundle = joblib.load(MODEL_FILE)
            model = bundle["model"]
            frame = pd.DataFrame([{
                "weather": values.weather,
                "road_type": values.road_type,
                "light": "Darkness - lit" if (values.hour >= 22 or values.hour <= 5) else "Daylight",
                "vehicle_type": "Car",
                "area_type": "Urban",
                "speed_limit": round(values.vehicle_speed or 30),
                "hour": values.hour,
            }])
            classes = list(model.classes_)
            probabilities = model.predict_proba(frame)[0]
            severe_index = classes.index(1) if 1 in classes else int(len(classes) - 1)
            probability = round(float(probabilities[severe_index]), 4)
            risk_level = "Low" if probability < 0.33 else "Medium" if probability < 0.60 else "High"
            model_status = "TRAINED"
            factors = ["Random Forest probability based on supplied and inferred feature values."]
        except Exception as error:
            model_status = "MODEL_ERROR"
            factors = [f"Model could not be loaded or evaluated: {type(error).__name__}."]

    connection = request.app.state.database.connection
    cursor = connection.execute(
        """INSERT INTO risk_predictions
           (vehicle_id, timestamp, model_status, risk_level, probability, inputs, factors)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (values.vehicle_id, timestamp, model_status, risk_level, probability,
         values.model_dump_json(), json.dumps(factors)),
    )
    connection.commit()
    return {"prediction_id": cursor.lastrowid, "timestamp": timestamp,
            "model_status": model_status, "risk_level": risk_level,
            "probability": probability, "factors": factors}


@router.post("/e4/warning")
async def hotspot_warning(request: Request, location: GpsInput):
    connection = request.app.state.database.connection
    connection.execute(
        """INSERT INTO gps_readings
           (vehicle_id, latitude, longitude, speed_kmh, accuracy_m, timestamp, source)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (location.vehicle_id, location.latitude, location.longitude, location.speed_kmh,
         location.accuracy_m, utc_now(), location.source),
    )
    connection.commit()
    hotspots = connection.execute(
        "SELECT name, latitude, longitude, risk_category FROM accident_hotspots"
    ).fetchall()
    warnings = []
    for name, latitude, longitude, category in hotspots:
        distance = haversine_km(location.latitude, location.longitude, latitude, longitude)
        if distance <= 5.0:
            warnings.append({"hotspot_name": name, "distance_km": round(distance, 3),
                             "risk_category": category,
                             "message": "ACCIDENT-PRONE ZONE AHEAD – SLOW DOWN AND DRIVE CAREFULLY."})
    warnings.sort(key=lambda item: item["distance_km"])
    return {"vehicle_id": location.vehicle_id, "latitude": location.latitude,
            "longitude": location.longitude, "warnings": warnings}


@router.post("/e5/contacts")
async def add_contact(request: Request, contact: ContactInput):
    now = utc_now()
    cursor = request.app.state.database.connection.execute(
        "INSERT INTO emergency_contacts (name, phone, enabled, created_at) VALUES (?, ?, ?, ?)",
        (contact.name, contact.phone, int(contact.enabled), now),
    )
    request.app.state.database.connection.commit()
    return {"id": cursor.lastrowid, "name": contact.name, "phone": contact.phone,
            "enabled": contact.enabled, "created_at": now}


@router.get("/e5/contacts")
async def list_contacts(request: Request):
    rows = request.app.state.database.connection.execute(
        "SELECT id, name, phone, enabled, created_at FROM emergency_contacts ORDER BY id"
    ).fetchall()
    return [{"id": r[0], "name": r[1], "phone": r[2], "enabled": bool(r[3]), "created_at": r[4]} for r in rows]


@router.post("/e5/notify")
async def notify_emergency(request: Request, notification: NotificationInput):
    confirmation = request.app.state.database.connection.execute(
        "SELECT status FROM accident_confirmations WHERE incident_id=?",
        (notification.incident_id,),
    ).fetchone()
    if not confirmation or confirmation[0] != "Confirmed Accident":
        raise HTTPException(status_code=409, detail="Emergency notification requires a confirmed accident")
    latitude = notification.latitude
    longitude = notification.longitude
    if latitude is None or longitude is None:
        gps = request.app.state.database.connection.execute(
            """SELECT latitude, longitude FROM gps_readings
               WHERE vehicle_id=? ORDER BY id DESC LIMIT 1""",
            (notification.vehicle_id,),
        ).fetchone()
        if gps:
            latitude, longitude = gps
    if latitude is None or longitude is None:
        raise HTTPException(status_code=422, detail="A latest valid GPS position is unavailable")
    maps_url = f"https://maps.google.com/?q={latitude},{longitude}"
    message = (
        "ROAD ACCIDENT ALERT!\n\nAn accident has been confirmed.\n\n"
        f"Vehicle ID: {notification.vehicle_id}\nLatitude: {latitude}\nLongitude: {longitude}\n"
        f"Time: {utc_now()}\n\nLocation:\n{maps_url}\n\n"
        "Please contact emergency services immediately."
    )
    contacts = request.app.state.database.connection.execute(
        "SELECT id, name, phone FROM emergency_contacts WHERE enabled=1"
    ).fetchall()
    if not contacts:
        raise HTTPException(status_code=422, detail="No enabled emergency contacts are configured")
    now = utc_now()
    entries = []
    for contact_id, name, phone in contacts:
        cursor = request.app.state.database.connection.execute(
            """INSERT OR IGNORE INTO notification_history
               (incident_id, contact_id, phone, channel, status, message, maps_url, timestamp)
               VALUES (?, ?, ?, 'SMS', 'GSM_NOT_CONFIGURED', ?, ?, ?)""",
            (notification.incident_id, contact_id, phone, message, maps_url, now),
        )
        entries.append({"contact": name, "phone": phone,
                        "status": "GSM_NOT_CONFIGURED" if cursor.rowcount else "DUPLICATE_PREVENTED"})
    request.app.state.database.connection.commit()
    return {"incident_id": notification.incident_id, "maps_url": maps_url,
            "notifications": entries, "sms_configured": False,
            "disclaimer": "SMS is not sent unless a configured GSM provider is integrated."}


@router.post("/e6/weather")
async def store_vehicle_weather(request: Request, location: WeatherGpsInput):
    import httpx

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            response = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": location.latitude,
                    "longitude": location.longitude,
                    "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code",
                    "timezone": "auto",
                },
            )
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise HTTPException(status_code=502, detail="Public weather provider is unavailable") from error

    current = data.get("current") or {}
    units = data.get("current_units") or {}
    now = utc_now()
    temperature = current.get("temperature_2m")
    humidity = current.get("relative_humidity_2m")
    precipitation = current.get("precipitation")
    weather_code = current.get("weather_code")
    cursor = request.app.state.database.connection.execute(
        """INSERT INTO weather_readings
           (vehicle_id, latitude, longitude, temperature_c, humidity_percent,
            precipitation_mm, weather_code, visibility_m, source, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'OPEN_METEO_GPS', ?)""",
        (location.vehicle_id, location.latitude, location.longitude, temperature,
         humidity, precipitation, weather_code, now),
    )
    request.app.state.database.connection.commit()
    return {
        "weather_reading_id": cursor.lastrowid,
        "status": "LIVE_PUBLIC_WEATHER",
        "source": "Open-Meteo",
        "location": {"latitude": location.latitude, "longitude": location.longitude},
        "current": current,
        "units": units,
        "disclaimer": "Humidity alone is not proof of fog or rainfall.",
    }


@router.get("/e6/latest")
async def latest_vehicle_weather(request: Request):
    row = request.app.state.database.connection.execute(
        """SELECT vehicle_id, latitude, longitude, temperature_c, humidity_percent,
                  precipitation_mm, weather_code, visibility_m, source, timestamp
           FROM weather_readings ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    if row is None:
        return {"status": "NOT_REQUESTED", "current": None}
    return {
        "status": "AVAILABLE",
        "vehicle_id": row[0],
        "location": {"latitude": row[1], "longitude": row[2]},
        "current": {
            "temperature_c": row[3],
            "relative_humidity_2m": row[4],
            "precipitation_mm": row[5],
            "weather_code": row[6],
            "visibility_m": row[7],
        },
        "source": row[8],
        "timestamp": row[9],
    }
