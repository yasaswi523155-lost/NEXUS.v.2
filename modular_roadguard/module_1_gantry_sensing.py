from __future__ import annotations

import json
import threading
from time import monotonic, sleep
from typing import Optional

try:
    from .config_and_bus import EventBus, HardwareConfig
except ImportError:
    from config_and_bus import EventBus, HardwareConfig


class GantrySensing:
    def __init__(self, bus: EventBus, config: HardwareConfig) -> None:
        self.bus = bus
        self.config = config
        self._stop = threading.Event()
        self._serial = None
        self._last_sequence: dict[str, int] = {}

    def start(self) -> None:
        self._stop.clear()
        if self.config.esp32_serial_port:
            try:
                import serial
                self._serial = serial.Serial(
                    self.config.esp32_serial_port,
                    self.config.esp32_baud,
                    timeout=1,
                )
            except Exception as exc:
                self.bus.publish("hardware_status", {
                    "module": "M1", "status": "ERROR", "detail": str(exc)
                }, "module_1")
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)
        if self._serial:
            self._serial.close()

    def normalize(self, message: dict) -> Optional[dict]:
        required = ("device_id", "timestamp", "sequence_number", "ldr_raw")
        if any(key not in message for key in required):
            return None
        ldr = message["ldr_raw"]
        if not isinstance(ldr, (int, float)) or not 0 <= ldr <= 4095:
            return None
        sequence = int(message["sequence_number"])
        device = str(message["device_id"])
        if sequence <= self._last_sequence.get(device, -1):
            return None
        self._last_sequence[device] = sequence
        return {
            "device_id": device,
            "timestamp": message["timestamp"],
            "sequence_number": sequence,
            "ldr_raw": int(ldr),
            "ultrasonic_cm": message.get("ultrasonic_cm"),
            "visibility_status": (
                "LOW_LIGHT" if ldr < self.config.low_light_threshold else "NORMAL"
            ),
        }

    def ingest_json(self, message: dict) -> bool:
        normalized = self.normalize(message)
        if normalized is None:
            self.bus.publish("sensor_invalid", {
                "module": "M1", "reason": "missing, invalid, or duplicate data"
            }, "module_1")
            return False
        self.bus.publish("sensor_readings", normalized, "module_1")
        return True

    def _read_http(self) -> Optional[dict]:
        if not self.config.esp32_http_url:
            return None
        try:
            import urllib.request
            with urllib.request.urlopen(self.config.esp32_http_url, timeout=2) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            return None

    def _run(self) -> None:
        while not self._stop.is_set():
            message = None
            if self._serial and self._serial.is_open:
                try:
                    line = self._serial.readline()
                    message = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    message = None
            else:
                message = self._read_http()
            if message:
                self.ingest_json(message)
            if not self._serial and not self.config.esp32_http_url:
                self.bus.publish("hardware_status", {
                    "module": "M1", "status": "DISCONNECTED",
                    "detail": "No ESP32 serial or HTTP source configured"
                }, "module_1")
            sleep(1)
