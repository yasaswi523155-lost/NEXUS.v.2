from datetime import datetime, timedelta, timezone
from typing import Literal


class Esp32ConnectionManager:
    def __init__(self, stale_seconds: int = 10):
        self.stale_seconds = stale_seconds
        self.last_seen: dict[str, datetime] = {}
        self.errors: dict[str, str] = {}

    def mark_connected(self, device_id: str, now: datetime | None = None) -> None:
        self.last_seen[device_id] = now or datetime.now(timezone.utc)
        self.errors.pop(device_id, None)

    def mark_error(self, device_id: str, error: str) -> None:
        self.errors[device_id] = error

    def status(
        self, device_id: str, now: datetime | None = None
    ) -> Literal["CONNECTED", "DISCONNECTED", "ERROR", "UNKNOWN"]:
        if device_id in self.errors:
            return "ERROR"
        seen = self.last_seen.get(device_id)
        if seen is None:
            return "UNKNOWN"
        if (now or datetime.now(timezone.utc)) - seen > timedelta(seconds=self.stale_seconds):
            return "DISCONNECTED"
        return "CONNECTED"
