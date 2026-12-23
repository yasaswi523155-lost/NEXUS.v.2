from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.main import create_app


def valid_message():
    return {
        "device_id": "test-esp32",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sequence_number": 1,
        "firmware_version": "0.1.0",
        "ultrasonic": {"distance_cm": 80.0},
        "acceleration": {"x_g": 0.1, "y_g": 0.1, "z_g": 1.0},
        "gyroscope": {"x_dps": 1.0, "y_dps": 1.0, "z_dps": 1.0},
        "ldr_raw": 3000,
        "sensor_validity": {
            "ultrasonic": True,
            "mpu6050_accel": True,
            "mpu6050_gyro": True,
            "ldr": True,
        },
    }


def test_sensor_api_accepts_valid_message(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "sensor.db"))
    with TestClient(create_app()) as client:
        response = client.post("/api/sensors/readings", json=valid_message())
        dashboard_status = client.get("/api/system/status")
        analytics = client.get("/api/analytics?period=24h")
    assert response.status_code == 200
    body = response.json()
    assert body["accepted"] is True
    assert body["device_status"] == "CONNECTED"
    assert body["m3_accident_risk"]["category"] == "LOW"
    sensor = dashboard_status.json()["sensor"]
    assert sensor["source"] == "ESP32_SENSOR"
    assert sensor["sensor_validity"]["ultrasonic"] is True
    assert sensor["ultrasonic_cm"] == 80.0
    analytics_body = analytics.json()
    assert analytics_body["sensor_reading_count"] == 1
    assert analytics_body["sensor_history"][0]["source"] == "ESP32"


def test_safety_context_includes_high_validated_risk_and_active_alert(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "safety-risk.db"))
    message = valid_message()
    message["ultrasonic"]["distance_cm"] = 10.0
    message["acceleration"]["x_g"] = 3.0

    with TestClient(create_app()) as client:
        accepted = client.post("/api/sensors/readings", json=message)
        context = client.get("/api/safety/context")

    assert accepted.status_code == 200
    assert context.status_code == 200
    body = context.json()
    assert body["recorded_risk"]["category"] == "HIGH"
    assert any(alert["title"] == "High risk detected" for alert in body["alerts"])


def test_sensor_api_rejects_missing_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "sensor.db"))
    message = valid_message()
    del message["sequence_number"]
    with TestClient(create_app()) as client:
        response = client.post("/api/sensors/readings", json=message)
    assert response.status_code == 422


def test_sensor_api_rejects_duplicate_or_older_sequence(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "sensor-sequence.db"))
    with TestClient(create_app()) as client:
        first = client.post("/api/sensors/readings", json=valid_message())
        assert first.status_code == 200

        duplicate = valid_message()
        response = client.post("/api/sensors/readings", json=duplicate)
        assert response.status_code == 409
        assert "sequence number" in response.json()["detail"]

        older = valid_message()
        older["sequence_number"] = 0
        response = client.post("/api/sensors/readings", json=older)
        assert response.status_code == 409
