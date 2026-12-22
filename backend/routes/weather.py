import logging

import httpx
from fastapi import APIRouter, HTTPException, Query


router = APIRouter(prefix="/api/weather", tags=["public-data"])
logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_FIELDS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,weather_code,wind_speed_10m,is_day"
)


@router.get("")
async def current_weather(city: str = Query(min_length=2, max_length=80)):
    city = city.strip()
    if len(city) < 2:
        raise HTTPException(status_code=422, detail="Enter a city name")

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            location_response = await client.get(
                GEOCODING_URL,
                params={"name": city, "count": 1, "language": "en", "format": "json"},
            )
            location_response.raise_for_status()
            results = location_response.json().get("results") or []
            if not results:
                raise HTTPException(status_code=404, detail="City not found")
            location = results[0]
            weather_response = await client.get(
                FORECAST_URL,
                params={
                    "latitude": location["latitude"],
                    "longitude": location["longitude"],
                    "current": CURRENT_FIELDS,
                    "timezone": "auto",
                },
            )
            weather_response.raise_for_status()
            weather = weather_response.json()
    except HTTPException:
        raise
    except (httpx.HTTPError, KeyError, ValueError) as error:
        logger.exception("Public weather lookup failed")
        raise HTTPException(
            status_code=502,
            detail="Live public weather data is temporarily unavailable",
        ) from error

    current = weather.get("current")
    units = weather.get("current_units")
    if not isinstance(current, dict) or not isinstance(units, dict):
        raise HTTPException(status_code=502, detail="Weather provider returned incomplete data")
    return {
        "status": "LIVE_PUBLIC_WEATHER",
        "location": {
            "name": location.get("name"),
            "admin1": location.get("admin1"),
            "country": location.get("country"),
        },
        "current": current,
        "units": units,
        "source": "Open-Meteo",
        "source_url": "https://open-meteo.com/",
        "disclaimer": "Current public weather context only; not a vehicle sensor or accident prediction.",
    }
