from datetime import datetime, timedelta, timezone


class PrivacyService:
    def __init__(self, retention_hours: int = 24) -> None:
        self.retention_hours = retention_hours

    def status(self) -> dict:
        return {
            "status": "ACTIVE",
            "raw_images_saved": False,
            "identity_tracking": False,
            "retention_hours": self.retention_hours,
        }

    def configure(self, retention_hours: int) -> dict:
        self.retention_hours = max(1, min(720, int(retention_hours)))
        return self.status()

    def delete_metadata(self, runtime_state) -> dict:
        runtime_state.events.clear()
        runtime_state.update("sensor", {})
        return {"deleted": True, "anonymous_events_deleted": True}
