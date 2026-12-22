from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timezone
from typing import Callable


class MockHardwareService:
    """Generates clearly labelled demonstration sensor readings."""

    def __init__(self, publish: Callable[[dict], None], interval_seconds: float = 1.0) -> None:
        self.publish = publish
        self.interval_seconds = max(0.25, float(interval_seconds))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.sequence = int(time.time())

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="nexus-mock-hardware", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def status(self) -> dict:
        return {
            "state": "RUNNING" if self._thread and self._thread.is_alive() else "STOPPED",
            "detail": "Simulated hardware demonstration; not live ESP32 telemetry.",
            "last_packet_at": datetime.now(timezone.utc).isoformat() if self._thread and self._thread.is_alive() else None,
        }

    def _run(self) -> None:
        while not self._stop.is_set():
            phase = (time.monotonic() % 60) / 60
            distance1 = 220 - (phase * 190) if phase < 0.5 else 30 + ((phase - 0.5) * 380)
            distance1 = max(25.0, min(400.0, distance1))
            distance2 = distance1 + 35 + 8 * math.sin(time.monotonic())
            ldr_raw = int(3000 - 2200 * ((math.sin(time.monotonic() / 5) + 1) / 2))
            now = datetime.now(timezone.utc).isoformat()
            self.publish({
                "device_id": "MOCK-HARDWARE-DEMO",
                "timestamp": now,
                "sequence_number": self.sequence,
                "firmware_version": "MOCK-DEMO-1",
                "ultrasonic": {"distance_cm": round(distance1, 1)},
                "ldr_raw": ldr_raw,
                "sensor_validity": {
                    "ultrasonic": True,
                    "mpu6050_accel": False,
                    "mpu6050_gyro": False,
                    "ldr": True,
                    "vibration": False,
                    "gps": False,
                },
            })
            self.sequence += 1
            self._stop.wait(self.interval_seconds)
