from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from backend.core.config import get_settings
from backend.core.database import Database
from backend.routes.health import router as health_router
from backend.routes.sensors import router as sensors_router
from backend.routes.modules import router as modules_router
from backend.routes.history import router as history_router
from backend.routes.alerts import router as alerts_router
from backend.routes.analytics import router as analytics_router
from backend.routes.configuration import router as configuration_router
from backend.routes.auth import router as auth_router
from backend.routes.realtime import router as realtime_router
from backend.routes.demo import module_router as demo_module_router
from backend.routes.demo import router as demo_router
from backend.routes.weather import router as weather_router
from backend.app.api import router as laptop_system_router
from backend.app.common.state import RuntimeState
from backend.app.common.simulation.service import SimulationService
from backend.app.modules.module_4_driver_drowsiness.service import DrowsinessService
from backend.app.modules.module_5_privacy_preservation.service import PrivacyService
from backend.app.common.simulation.api import router as simulation_router
from backend.app.modules.module_4_driver_drowsiness.api import router as laptop_camera_router
from backend.modules.intelligent_modules import router as intelligent_modules_router
from backend.routes.accident_spots import router as accident_spots_router
from backend.hardware.serial_bridge import SerialBridge
from backend.hardware.mock_hardware import MockHardwareService
import httpx


@asynccontextmanager
async def lifespan(application: FastAPI):
    settings = get_settings()
    application.state.database = Database(settings.database_path)
    application.state.database.initialize()
    application.state.runtime = RuntimeState()
    application.state.simulation = SimulationService(application.state.runtime)
    application.state.drowsiness = DrowsinessService(application.state.runtime)
    application.state.privacy = PrivacyService()
    application.state.serial_bridge = None
    application.state.mock_hardware = None

    def post_reading(payload: dict) -> None:
        try:
            httpx.post(
                f"http://127.0.0.1:{settings.api_port}/api/sensors/readings",
                json=payload,
                timeout=2,
            )
        except httpx.HTTPError:
            pass

    if settings.mock_hardware_enabled:
        application.state.mock_hardware = MockHardwareService(
            post_reading,
            interval_seconds=settings.mock_hardware_interval_seconds,
        )
        application.state.mock_hardware.start()
    elif settings.serial_bridge_enabled:
        application.state.serial_bridge = SerialBridge(
            post_reading,
            port=settings.serial_port,
            baud_rate=settings.serial_baud,
        )
        application.state.serial_bridge.start()
    yield
    if application.state.serial_bridge is not None:
        application.state.serial_bridge.stop()
    if application.state.mock_hardware is not None:
        application.state.mock_hardware.stop()
    application.state.drowsiness.stop_camera()
    application.state.drowsiness.close()
    application.state.simulation.stop()
    application.state.database.close()


def create_app() -> FastAPI:
    get_settings.cache_clear()
    application = FastAPI(
        title="NEXUS API",
        description="Local-first ESP32 and road-safety monitoring API.",
        version="0.2.0",
        lifespan=lifespan,
    )
    application.include_router(health_router)
    application.include_router(sensors_router)
    application.include_router(modules_router)
    application.include_router(history_router)
    application.include_router(alerts_router)
    application.include_router(analytics_router)
    application.include_router(configuration_router)
    application.include_router(auth_router)
    application.include_router(realtime_router)
    application.include_router(demo_router)
    application.include_router(demo_module_router)
    application.include_router(weather_router)
    application.include_router(laptop_system_router)
    application.include_router(simulation_router)
    application.include_router(laptop_camera_router)
    application.include_router(intelligent_modules_router)
    application.include_router(accident_spots_router)
    return application


app = create_app()


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )
