import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("ROADGUARD_SECRET_KEY", "development-only-change-me")
    DATABASE_PATH = os.environ.get(
        "ROADGUARD_DATABASE_PATH",
        str(PROJECT_ROOT / "instance" / "roadguard.db"),
    )
    DEBUG = os.environ.get("ROADGUARD_DEBUG", "false").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    API_BASE_URL = os.environ.get("ROADGUARD_API_BASE_URL", "http://127.0.0.1:8001")
