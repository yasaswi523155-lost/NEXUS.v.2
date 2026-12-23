from fastapi.testclient import TestClient

from backend.main import create_app
from backend.routes import weather


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeWeatherClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, url, params):
        if url == weather.GEOCODING_URL:
            return FakeResponse({
                "results": [{
                    "name": "Bengaluru",
                    "admin1": "Karnataka",
                    "country": "India",
                    "latitude": 12.97,
                    "longitude": 77.59,
                }]
            })
        return FakeResponse({
            "current": {
                "time": "2026-12-12T10:00",
                "temperature_2m": 25.0,
                "relative_humidity_2m": 60,
                "apparent_temperature": 26.0,
                "precipitation": 0.0,
                "weather_code": 1,
                "wind_speed_10m": 8.0,
                "is_day": 1,
            },
            "current_units": {
                "temperature_2m": "°C",
                "relative_humidity_2m": "%",
                "apparent_temperature": "°C",
                "precipitation": "mm",
                "weather_code": "wmo code",
                "wind_speed_10m": "km/h",
                "is_day": "",
            },
        })


def test_current_weather_returns_public_source_and_units(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "weather.db"))
    monkeypatch.setattr(weather.httpx, "AsyncClient", FakeWeatherClient)
    with TestClient(create_app()) as client:
        response = client.get("/api/weather", params={"city": "Bengaluru"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "LIVE_PUBLIC_WEATHER"
    assert body["location"]["country"] == "India"
    assert body["current"]["temperature_2m"] == 25.0
    assert body["units"]["temperature_2m"] == "°C"
    assert "not a vehicle sensor" in body["disclaimer"]


def test_weather_rejects_empty_city_without_calling_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("ROADGUARD_API_DATABASE_PATH", str(tmp_path / "weather.db"))
    with TestClient(create_app()) as client:
        response = client.get("/api/weather", params={"city": " "})

    assert response.status_code == 422
