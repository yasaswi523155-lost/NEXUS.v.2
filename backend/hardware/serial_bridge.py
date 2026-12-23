from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timezone
from typing import Callable

import serial
from serial.tools import list_ports


JSON_LINE = re.compile(r"@NEXUS\s*(\{.*\})\s*$")


class SerialBridge:
    def __init__(
        self,
        api_post: Callable[[dict], None],
        port: str | None = None,
        baud_rate: int = 115200,
    ) -> None:
        self.api_post = api_post
        self.port = port
        self.baud_rate = baud_rate
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Epoch seconds are unlikely to collide with device sequence counters
        # and remain monotonically usable after bridge restarts.
        self.sequence = int(time.time())
        self.status_data = {
            "state": "STARTING",
            "port": port,
            "detail": "Serial bridge starting.",
            "last_packet_at": None,
        }
        self._status_lock = threading.Lock()

    def status(self) -> dict:
        with self._status_lock:
            return dict(self.status_data)

    def set_status(self, state: str, port: str | None = None, detail: str | None = None) -> None:
        with self._status_lock:
            self.status_data["state"] = state
            if port:
                self.status_data["port"] = port
            if detail:
                self.status_data["detail"] = detail

    @staticmethod
    def auto_detect_port() -> str | None:
        for item in list_ports.comports():
            description = f"{item.device} {item.description or ''} {item.manufacturer or ''}".upper()
            if any(token in description for token in ("ESP32", "USB-SERIAL", "CP210", "CH340", "CH341")):
                return item.device
        ports = list(list_ports.comports())
        return ports[0].device if len(ports) == 1 else None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="nexus-serial-bridge", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.set_status("STOPPED", detail="Serial bridge stopped.")

    def _run(self) -> None:
        connection = None
        while not self._stop.is_set():
            try:
                port = self.port or self.auto_detect_port()
                if not port:
                    self.set_status("WAITING", detail="No ESP32/USB-UART COM port detected.")
                    time.sleep(2)
                    continue
                connection = serial.Serial(port, self.baud_rate, timeout=1)
                self.set_status("CONNECTED", port, f"Serial port {port} opened.")
                while not self._stop.is_set():
                    raw = connection.readline()
                    if not raw:
                        continue
                    try:
                        line = raw.decode("utf-8", errors="ignore").strip()
                    except UnicodeDecodeError:
                        continue
                    match = JSON_LINE.match(line)
                    if not match:
                        continue
                    try:
                        packet = json.loads(match.group(1))
                        self._publish(packet)
                        with self._status_lock:
                            self.status_data["last_packet_at"] = datetime.now(timezone.utc).isoformat()
                    except (json.JSONDecodeError, KeyError, ValueError):
                        self.set_status("CONNECTED", port, "Serial port open; packet format/JSON invalid.")
                        continue
            except (serial.SerialException, OSError):
                self.set_status("ERROR", getattr(connection, "port", None), "Serial port unavailable or in use.")
                time.sleep(2)
            finally:
                if connection is not None:
                    try:
                        connection.close()
                    except Exception:
                        pass
                    connection = None
                    self.set_status("DISCONNECTED", port if 'port' in locals() else None, "Serial port closed.")

    def _publish(self, packet: dict) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        front = packet.get("distance1_cm")
        second = packet.get("distance2_cm")
        ultrasonic = front if isinstance(front, (int, float)) and front >= 2 else second
        ultrasonic_valid = isinstance(ultrasonic, (int, float)) and 2 <= ultrasonic <= 400
        ldr_raw = packet.get("ldr_raw")
        ldr_valid = isinstance(ldr_raw, (int, float)) and 0 <= ldr_raw <= 4095

        payload = {
            "device_id": str(packet.get("device_id", "ROAD-SAFETY-ESP32")),
            "timestamp": timestamp,
            "sequence_number": self.sequence,
            "firmware_version": str(packet.get("firmware_version", "ARDUINO-1")),
            "sensor_validity": {
                "ultrasonic": ultrasonic_valid,
                "mpu6050_accel": False,
                "mpu6050_gyro": False,
                "ldr": ldr_valid,
                "vibration": False,
                "gps": False,
            },
        }
        if ultrasonic_valid:
            payload["ultrasonic"] = {"distance_cm": float(ultrasonic)}
        if ldr_valid:
            payload["ldr_raw"] = int(ldr_raw)

        self.api_post(payload)
        self.sequence += 1
