from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="ROADGUARD_",
    )

    api_host: str = "127.0.0.1"
    api_port: int = 8001
    api_database_path: str = "instance/roadguard.db"
    simulation_enabled: bool = False
    api_secret_key: str = "roadguard-development-only-change-me"
    serial_port: str | None = None
    serial_baud: int = 115200
    serial_bridge_enabled: bool = True
    mock_hardware_enabled: bool = False
    mock_hardware_interval_seconds: float = 1.0

    @property
    def database_path(self) -> Path:
        path = Path(self.api_database_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
