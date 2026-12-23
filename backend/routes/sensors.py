import json
import sqlite3
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from backend.modules.m1_low_visibility import assess_low_visibility
from backend.modules.m3_accident_risk import estimate_risk
from backend.modules.m5_privacy import store_anonymous_event
from backend.schemas.sensor_message import Esp32SensorMessage


router = APIRouter(prefix="/api", tags=["sensors"])


@router.post("/sensors/readings")
async def ingest_reading(request: Request, message: Esp32SensorMessage):
    now = datetime.now(timezone.utc)
    timestamp = message.timestamp
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    if abs((now - timestamp).total_seconds()) > 10:
        raise HTTPException(status_code=422, detail="Sensor timestamp is stale")

    database = request.app.state.database
    connection = database.connection
    previous = connection.execute(
        """SELECT MAX(sequence_number) FROM sensor_readings WHERE device_id = ?""",
        (message.device_id,),
    ).fetchone()
    if previous is not None and previous[0] is not None:
        if message.sequence_number <= int(previous[0]):
            raise HTTPException(
                status_code=409,
                detail="Sensor sequence number is a duplicate or older reading",
            )
    connection.execute(
        """INSERT INTO devices
           (device_id, firmware_version, connection_state, last_seen_at, updated_at)
           VALUES (?, ?, 'CONNECTED', ?, ?)
           ON CONFLICT(device_id) DO UPDATE SET
             firmware_version=excluded.firmware_version,
             connection_state='CONNECTED',
             last_seen_at=excluded.last_seen_at,
             updated_at=excluded.updated_at""",
        (message.device_id, message.firmware_version, timestamp.isoformat(), now.isoformat()),
    )
    primary_sensor_valid = bool(
        (message.sensor_validity.ultrasonic and message.ultrasonic is not None)
        or (message.sensor_validity.ldr and message.ldr_raw is not None)
    )
    try:
        connection.execute(
            """INSERT INTO sensor_readings
               (device_id, sequence_number, timestamp, ultrasonic_cm,
                accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z,
                ldr_raw, sensor_valid, received_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                message.device_id,
                message.sequence_number,
                timestamp.isoformat(),
                message.ultrasonic.distance_cm if message.ultrasonic else None,
                message.acceleration.x_g if message.acceleration else None,
                message.acceleration.y_g if message.acceleration else None,
                message.acceleration.z_g if message.acceleration else None,
                message.gyroscope.x_dps if message.gyroscope else None,
                message.gyroscope.y_dps if message.gyroscope else None,
                message.gyroscope.z_dps if message.gyroscope else None,
                message.ldr_raw,
                int(primary_sensor_valid),
                now.isoformat(),
            ),
        )
    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise HTTPException(
            status_code=409,
            detail="Sensor sequence number is a duplicate or replay",
        ) from error

    payload = message.model_dump(mode="python")
    payload["timestamp"] = timestamp
    payload["sensor_validity"] = vars(message.sensor_validity)
    m1 = assess_low_visibility(payload["ldr_raw"], payload["sensor_validity"]["ldr"])
    risk = estimate_risk(payload)
    cursor = connection.execute(
        """INSERT INTO risk_assessments
           (device_id, timestamp, category, reasons, sensor_snapshot)
           VALUES (?, ?, ?, ?, ?)""",
        (
            message.device_id,
            timestamp.isoformat(),
            risk["category"],
            json.dumps(risk["reasons"]),
            json.dumps(payload, default=str),
        ),
    )
    if risk["category"] == "HIGH":
        connection.execute(
            """INSERT INTO alerts
               (device_id, category, severity, title, message, acknowledged, timestamp)
               VALUES (?, 'risk', 'critical', 'High risk detected',
                       'A rule-based risk threshold was crossed.', 0, ?)""",
            (message.device_id, timestamp.isoformat()),
        )
    connection.commit()

    store_anonymous_event(
        database.path,
        "sensor_reading",
        "ESP32",
        risk["category"],
        timestamp.isoformat(),
        {"device_id": message.device_id, "sequence_number": message.sequence_number},
    )
    simulated_source = message.device_id.startswith("MOCK-HARDWARE")
    request.app.state.runtime.update("sensor", {
        "ultrasonic_cm": message.ultrasonic.distance_cm if message.ultrasonic else None,
        "accel_x": message.acceleration.x_g if message.acceleration else None,
        "accel_y": message.acceleration.y_g if message.acceleration else None,
        "accel_z": message.acceleration.z_g if message.acceleration else None,
        "gyro_x": message.gyroscope.x_dps if message.gyroscope else None,
        "gyro_y": message.gyroscope.y_dps if message.gyroscope else None,
        "gyro_z": message.gyroscope.z_dps if message.gyroscope else None,
        "ldr_raw": message.ldr_raw,
        "sensor_validity": {
            "ultrasonic": message.sensor_validity.ultrasonic,
            "mpu6050_accel": message.sensor_validity.mpu6050_accel,
            "mpu6050_gyro": message.sensor_validity.mpu6050_gyro,
            "ldr": message.sensor_validity.ldr,
        },
        "ldr_class": (
            "DAYLIGHT" if message.ldr_raw is not None and message.ldr_raw >= 2200
            else "LOW_LIGHT" if message.ldr_raw is not None and message.ldr_raw >= 800
            else "DARK" if message.ldr_raw is not None
            else "UNKNOWN"
        ),
        "source": "MOCK_HARDWARE_SENSOR" if simulated_source else "ESP32_SENSOR",
        "timestamp": timestamp.isoformat(),
        "device_id": message.device_id,
        "vibration": message.vibration,
        "gps": message.gps.model_dump(mode="python") if message.gps else None,
        "dht11": message.dht11.model_dump(mode="python") if message.dht11 else None,
        "rain_detected": message.rain_detected,
    })
    connection.execute(
        """INSERT INTO vehicles
           (vehicle_id, display_name, connection_state, last_seen_at, updated_at)
           VALUES (?, ?, 'CONNECTED', ?, ?)
           ON CONFLICT(vehicle_id) DO UPDATE SET
             connection_state='CONNECTED',
             last_seen_at=excluded.last_seen_at,
             updated_at=excluded.updated_at""",
        (message.device_id, message.device_id, timestamp.isoformat(), now.isoformat()),
    )
    if message.gps:
        connection.execute(
            """INSERT INTO gps_readings
               (vehicle_id, latitude, longitude, speed_kmh, accuracy_m, timestamp, source)
               VALUES (?, ?, ?, ?, ?, ?, 'ESP32_SENSOR')""",
            (
                message.device_id,
                message.gps.latitude,
                message.gps.longitude,
                message.gps.speed_kmh,
                message.gps.accuracy_m,
                timestamp.isoformat(),
            ),
        )
    if message.dht11 or message.rain_detected is not None:
        connection.execute(
            """INSERT INTO weather_readings
               (vehicle_id, latitude, longitude, temperature_c, humidity_percent,
                precipitation_mm, weather_code, visibility_m, source, timestamp)
               VALUES (?, NULL, NULL, ?, ?, ?, NULL, NULL, 'ESP32_SENSOR', ?)""",
            (
                message.device_id,
                message.dht11.temperature_c if message.dht11 else None,
                message.dht11.humidity_percent if message.dht11 else None,
                1.0 if message.rain_detected else 0.0 if message.rain_detected is not None else None,
                timestamp.isoformat(),
            ),
        )
    connection.commit()
    request.app.state.runtime.add_event(
        "sensor_reading_accepted",
        {"device_id": message.device_id, "sequence_number": message.sequence_number},
        "ESP32",
    )
    return {
        "accepted": True,
        "device_status": "CONNECTED",
        "m1_low_visibility": m1,
        "m3_accident_risk": risk,
        "risk_assessment_id": cursor.lastrowid,
    }


@router.get("/devices")
async def device_status(request: Request):
    connection = request.app.state.database.connection
    rows = connection.execute(
        """SELECT device_id, firmware_version, connection_state, last_seen_at, updated_at
           FROM devices ORDER BY updated_at DESC"""
    ).fetchall()
    result = []
    now = datetime.now(timezone.utc)
    for row in rows:
        state = row[2]
        if row[3]:
            last_seen = datetime.fromisoformat(row[3])
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=timezone.utc)
            if (now - last_seen).total_seconds() > 10:
                state = "DISCONNECTED"
        result.append({
            "device_id": row[0],
            "firmware_version": row[1],
            "connection_state": state,
            "last_seen_at": row[3],
            "updated_at": row[4],
        })
    return result


@router.get("/risk/latest")
async def latest_risk(request: Request):
    row = request.app.state.database.connection.execute(
        """SELECT device_id, timestamp, category, reasons, sensor_snapshot
           FROM risk_assessments ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    if row is None:
        return {
            "category": "UNKNOWN",
            "reasons": ["No validated sensor reading has been received."],
            "sensor_snapshot": {},
        }
    return {
        "device_id": row[0],
        "timestamp": row[1],
        "category": row[2],
        "reasons": json.loads(row[3]),
        "sensor_snapshot": json.loads(row[4]),
    }
