from __future__ import annotations

import json
import threading
from queue import Queue


def parse_nmea_coordinate(value: str, direction: str) -> float | None:
    if not value or not direction:
        return None
    try:
        if "." not in value:
            return None
        split_at = 2 if direction in ("N", "S") else 3
        degrees = float(value[:split_at])
        minutes = float(value[split_at:])
        result = degrees + minutes / 60.0
        if direction in ("S", "W"):
            result = -result
        return round(result, 7)
    except (TypeError, ValueError):
        return None


def parse_gps_line(line: str) -> dict | None:
    if not line.startswith("$"):
        return None
    fields = line.rstrip("\r\n").split(",")
    if fields[0] not in ("$GPGGA", "$GNGGA", "$GPRMC", "$GNRMC"):
        return None
    if fields[0] in ("$GPGGA", "$GNGGA"):
        if len(fields) < 10 or fields[6] == "0":
            return None
        latitude = parse_nmea_coordinate(fields[2], fields[3])
        longitude = parse_nmea_coordinate(fields[4], fields[5])
        if latitude is None or longitude is None:
            return None
        return {
            "latitude": latitude,
            "longitude": longitude,
            "fix_quality": int(fields[6]),
            "satellites": int(fields[7]) if fields[7].isdigit() else None,
        }
    if len(fields) < 7 or fields[2] != "A":
        return None
    latitude = parse_nmea_coordinate(fields[3], fields[4])
    longitude = parse_nmea_coordinate(fields[5], fields[6])
    if latitude is None or longitude is None:
        return None
    speed_knots = float(fields[7]) if len(fields) > 7 and fields[7] else None
    return {
        "latitude": latitude,
        "longitude": longitude,
        "fix_quality": 1,
        "speed_knots": speed_knots,
    }


class MQTTPublisher:
    def __init__(self, broker: str, port: int, topic: str) -> None:
        self.broker = broker
        self.port = port
        self.topic = topic
        self._client = None
        self._connected = False

    def start(self) -> bool:
        if not self.broker:
            return False
        try:
            import paho.mqtt.client as mqtt
            self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            self._client.on_connect = self._on_connect
            self._client.connect(self.broker, self.port, keepalive=30)
            self._client.loop_start()
            return True
        except Exception:
            self._connected = False
            return False

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        self._connected = reason_code == 0

    def publish(self, payload: dict) -> bool:
        if self._client is None or not self._connected:
            return False
        result = self._client.publish(
            self.topic,
            json.dumps(payload, sort_keys=True),
            qos=1,
        )
        return result.rc == 0

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()


class GPSReader:
    def __init__(self, bus, port: str, baud: int) -> None:
        self.bus = bus
        self.port = port
        self.baud = baud
        self._stop = threading.Event()
        self._serial = None

    def start(self) -> bool:
        if not self.port:
            return False
        try:
            import serial
            self._serial = serial.Serial(self.port, self.baud, timeout=1)
        except Exception as exc:
            self.bus.publish("hardware_status", {
                "module": "GPS", "status": "DISCONNECTED", "detail": str(exc)
            }, "gps")
            return False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)
        if self._serial:
            self._serial.close()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                line = self._serial.readline().decode("ascii", "ignore").strip()
            except Exception:
                line = ""
                self._stop.wait(1)
            if line:
                position = parse_gps_line(line)
                if position:
                    self.bus.publish("gps_position", position, "gps")
