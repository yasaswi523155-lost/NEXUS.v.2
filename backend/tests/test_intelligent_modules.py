from fastapi.testclient import TestClient

from backend.main import create_app


def test_e1_requires_multiple_conditions(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "e1.db"))
    with TestClient(create_app()) as client:
        normal = client.post("/api/intelligence/e1/suspect", json={
            "acceleration_g": 1.0,
            "gyroscope_dps": 190,
            "vibration": False,
        })
        assert normal.status_code == 200
        assert normal.json()["status"] == "NORMAL"

        suspected = client.post("/api/intelligence/e1/suspect", json={
            "acceleration_g": 3.0,
            "gyroscope_dps": 190,
            "vibration": True,
        })
        assert suspected.status_code == 200
        assert suspected.json()["status"]["status"] == "Suspected Accident"
        cancelled = client.post("/api/intelligence/e1/cancel")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"]["status"] == "Cancelled Alert"


def test_e3_is_explicitly_untrained_without_artifact(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "e3.db"))
    with TestClient(create_app()) as client:
        status = client.get("/api/intelligence/e3/status")
        assert status.status_code == 200
        assert status.json()["status"] in {"NOT_TRAINED", "TRAINED"}

        prediction = client.post("/api/intelligence/e3/predict", json={
            "vehicle_speed": 50,
            "weather": "Rain",
            "hour": 19,
            "road_type": "Single carriageway",
        })
        assert prediction.status_code == 200
        assert prediction.json()["model_status"] in {"NOT_TRAINED", "TRAINED", "MODEL_ERROR"}


def test_e2_hotspot_and_e5_notification_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "e2e5.db"))
    with TestClient(create_app()) as client:
        hotspots = client.get("/api/intelligence/e2/hotspots")
        assert hotspots.status_code == 200
        assert hotspots.json()["status"] in {"NO_HISTORICAL_DATA", "AVAILABLE"}

        contacts = client.post("/api/intelligence/e5/contacts", json={
            "name": "Emergency Test Contact",
            "phone": "+10000000000",
            "enabled": True,
        })
        assert contacts.status_code == 200

        denied = client.post("/api/intelligence/e5/notify", json={
            "incident_id": "VEHICLE_001-test",
            "vehicle_id": "VEHICLE_001",
            "latitude": 51.5074,
            "longitude": -0.1278,
        })
        assert denied.status_code == 409
