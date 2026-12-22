from fastapi.testclient import TestClient

from backend.main import create_app


def test_system_status_identifies_laptop_simulation(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "laptop.db"))
    with TestClient(create_app()) as client:
        response = client.get("/api/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "LAPTOP_SIMULATION"
    assert body["camera"]["status"] in {"NOT_CONFIGURED", "LIVE_CAMERA", "CAMERA_ERROR"}
    assert body["m2"]["status"] == "NOT_CONFIGURED"
    assert body["m6"]["status"] == "NOT_CONFIGURED"


def test_safety_context_reports_all_modules_and_unavailable_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "safety.db"))
    with TestClient(create_app()) as client:
        response = client.get("/api/safety/context")

    assert response.status_code == 200
    body = response.json()
    assert set(body["modules"]) == {"M1", "M2", "M3", "M4", "M5", "M6"}
    assert body["recorded_risk"]["category"] == "UNKNOWN"
    assert body["weather"]["status"] == "NOT_REQUESTED"
    assert body["traffic"]["status"] == "NOT_MEASURED"


def test_simulation_scenarios_and_manual_values(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "laptop.db"))
    with TestClient(create_app()) as client:
        scenario = client.post("/api/simulation/scenario", json={"scenario": "OBSTACLE_NEARBY"})
        assert scenario.status_code == 200
        reading = client.post("/api/simulation/generate")
        assert reading.status_code == 200
        sensor = reading.json()
        assert sensor["source"] == "SIMULATED_SENSOR"
        assert 12 <= sensor["ultrasonic_cm"] <= 35

        manual = client.post("/api/simulation/manual", json={
            "ultrasonic_cm": 15,
            "ldr_raw": 300,
            "acceleration": {"x": -1.5, "y": 0, "z": 1},
            "gyroscope": {"x": 50, "y": 0, "z": 0},
        })
        assert manual.status_code == 200


def test_shared_demo_values_and_scenario_controls(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "demo.db"))
    with TestClient(create_app()) as client:
        selected = client.post(
            "/api/simulation/scenario",
            json={"scenario": "PEDESTRIAN_CROSSING"},
        )
        assert selected.status_code == 200
        client.post("/api/simulation/generate")
        state = client.get("/api/demo/state").json()

        assert state["mode"] == "DEMO MODE"
        assert state["sensor"]["source"] == "SIMULATED_SENSOR"
        assert state["demo"]["objects"][0]["category"] == "Pedestrian"
        assert state["demo"]["objects"][0]["simulated"] is True
        overview = client.get("/api/dashboard/overview")
        assert overview.status_code == 200
        assert overview.json()["mode"] == "DEMO MODE"
        analytics = client.get("/api/analytics?period=24h")
        assert analytics.status_code == 200
        assert analytics.json()["demo_event_count"] == 1
        assert analytics.json()["demo_risk_distribution"][state["demo"]["risk"]["category"]] == 1
        assert client.get("/api/analytics?period=invalid").status_code == 422
        risk = state["demo"]["risk"]
        expected = round(
            risk["breakdown"]["fatigue"] * 0.25
            + risk["breakdown"]["speed"] * 0.20
            + risk["breakdown"]["obstacle"] * 0.25
            + risk["breakdown"]["road"] * 0.15
            + risk["breakdown"]["movement"] * 0.15
        )
        assert risk["score"] == expected

        alerts = state["demo"]["alerts"]
        if alerts:
            alert_id = alerts[0]["id"]
            acknowledged = client.post(
                f"/api/demo/alerts/{alert_id}/acknowledge"
            )
            assert acknowledged.status_code == 200
            assert acknowledged.json()["status"] == "ACKNOWLEDGED"

        start = client.post("/api/demo/start")
        assert start.status_code == 200
        pause = client.post("/api/demo/pause")
        assert pause.status_code == 200
        assert pause.json()["paused"] is True
        reset = client.post("/api/demo/reset")
        assert reset.status_code == 200


def test_demo_alias_endpoints_return_explicit_simulation_labels(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "demo-api.db"))
    with TestClient(create_app()) as client:
        client.post("/api/simulation/scenario", json={"scenario": "DROWSY_DRIVING"})
        client.post("/api/simulation/generate")
        endpoints = [
            "/api/monitoring/status",
            "/api/driver/status",
            "/api/sensors",
            "/api/risk",
            "/api/ai-modules",
            "/api/people-animals",
            "/api/history",
        ]
        for endpoint in endpoints:
            response = client.get(endpoint)
            assert response.status_code == 200, endpoint
        assert client.get("/api/driver/status").json()["simulated"] is True
        assert client.get("/api/risk").json()["simulated"] is True


def test_drowsiness_status_and_manual_blink_control(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "laptop.db"))
    with TestClient(create_app()) as client:
        status = client.get("/api/modules/m4/status")
        assert status.status_code == 200
        assert status.json()["status"] in {"NO_FACE", "AWAKE", "DROWSY", "OCCLUDED"}

        response = client.post("/api/modules/m4/manual-blink", json={"enabled": True})
        assert response.status_code == 200
        assert response.json()["manual_blink_test"] is True


def test_drowsiness_simulation_updates_status_and_history(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "laptop.db"))
    with TestClient(create_app()) as client:
        simulated = client.post(
            "/api/drowsiness/simulation",
            json={"scenario": "DROWSY"},
        )
        assert simulated.status_code == 200
        assert simulated.json()["status"] == "DROWSY"
        assert simulated.json()["drowsiness_detected"] is True
        assert client.get("/api/safety/context").json()["drowsiness_simulated"] is True

        history = client.get("/api/drowsiness/history")
        assert history.status_code == 200

        monkeypatch.setattr(client.app.state.drowsiness.alarm, "_active", True)
        reset = client.post("/api/drowsiness/reset")
        assert reset.status_code == 200
        assert reset.json()["status"] in {"NO_FACE", "AWAKE"}
        assert reset.json()["alarm_active"] is False
        assert reset.json()["blink_count"] == 0
        assert client.get("/api/safety/context").json()["drowsiness_simulated"] is False


def test_privacy_delete_and_config(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "laptop.db"))
    with TestClient(create_app()) as client:
        configured = client.post("/api/privacy/config", json={"retention_hours": 12})
        assert configured.status_code == 200
        assert configured.json()["retention_hours"] == 12
        deleted = client.post("/api/privacy/delete")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
