from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock
from typing import Any


class RuntimeState:
    def __init__(self) -> None:
        self.lock = RLock()
        self.simulation: dict[str, Any] = {
            "mode": "LAPTOP_SIMULATION",
            "running": False,
            "paused": False,
            "scenario": "NORMAL_ROAD",
            "speed_hz": 1.0,
            "manual": False,
        }
        self.camera: dict[str, Any] = {
            "status": "NOT_CONFIGURED",
            "camera_index": None,
            "fps": 0.0,
            "frame_available": False,
            "last_timestamp": None,
        }
        self.drowsiness: dict[str, Any] = {
            "face_detected": False,
            "left_eye": "UNKNOWN",
            "right_eye": "UNKNOWN",
            "eye_closure_duration": 0.0,
            "ear": None,
            "eye_status": "UNKNOWN",
            "blink_detected": False,
            "blink_count": 0,
            "drowsiness_alert_count": 0,
            "drowsiness_detected": False,
            "camera_connected": False,
            "status": "NO_FACE",
            "confidence": None,
            "fps": 0.0,
            "last_timestamp": None,
            "alarm_active": False,
            "manual_blink_test": False,
            "yolo_face_detection": {
                "status": "NOT_CONFIGURED",
                "face_count": None,
                "confidence": None,
                "error": None,
            },
        }
        self.sensor: dict[str, Any] = {}
        self.demo: dict[str, Any] = {
            "driver_status": "UNKNOWN",
            "speed_kmh": None,
            "risk": {"score": 0, "category": "UNKNOWN", "breakdown": {}},
            "objects": [],
            "alerts": [],
            "history": [],
        }
        self.crash_confirmation: dict[str, Any] = {
            "status": "NORMAL",
            "incident_id": None,
            "suspected_at": None,
            "countdown_seconds": 10,
            "cancelled_at": None,
            "confirmed_at": None,
            "source": "NOT_CONNECTED",
            "details": {},
        }
        self.events: list[dict[str, Any]] = []

    def update(self, section: str, values: dict[str, Any]) -> None:
        with self.lock:
            target = getattr(self, section)
            target.update(values)

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "mode": "LAPTOP_SIMULATION",
                "simulation": dict(self.simulation),
                "camera": dict(self.camera),
                "drowsiness": dict(self.drowsiness),
                "sensor": dict(self.sensor),
                "demo": {
                    **self.demo,
                    "risk": dict(self.demo["risk"]),
                    "objects": list(self.demo["objects"]),
                    "alerts": list(self.demo["alerts"]),
                    "history": list(self.demo["history"]),
                },
                "crash_confirmation": dict(self.crash_confirmation),
                "events": list(reversed(self.events[-50:])),
            }

    def add_event(self, event_type: str, data: dict[str, Any], source: str) -> None:
        with self.lock:
            self.events.append({
                "type": event_type,
                "source": source,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": data,
            })
