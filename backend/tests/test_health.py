from fastapi.testclient import TestClient

from backend.main import create_app


def test_backend_health_reports_database_and_simulation_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "health.db"))
    monkeypatch.setenv("ROADGUARD_SIMULATION_ENABLED", "false")

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "connected",
        "simulation_enabled": False,
    }
