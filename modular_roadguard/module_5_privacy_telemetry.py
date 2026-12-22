from __future__ import annotations

import json
import os
import threading
import urllib.request
from datetime import datetime, timezone
from time import monotonic, sleep
from typing import Iterable

try:
    from .config_and_bus import EventBus, HardwareConfig
except ImportError:
    from config_and_bus import EventBus, HardwareConfig


class PrivacyTelemetry:
    def __init__(self, bus: EventBus, config: HardwareConfig) -> None:
        self.bus = bus
        self.config = config
        self._stop = threading.Event()
        self._latest = {}
        try:
            from .hardware_mqtt_gps import MQTTPublisher
        except ImportError:
            from hardware_mqtt_gps import MQTTPublisher
        self.mqtt = MQTTPublisher(
            config.mqtt_broker,
            config.mqtt_port,
            config.mqtt_topic,
        )

    def start(self) -> None:
        os.makedirs(self.config.log_directory, exist_ok=True)
        if self.config.mqtt_broker:
            self.mqtt.start()
        self._topics = {
            topic: self.bus.subscribe(topic)
            for topic in (
                "sensor_readings",
                "vehicle_detections",
                "drowsiness",
                "risk_assessment",
                "traffic_control",
                "hardware_status",
            )
        }
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)
        self.mqtt.stop()

    def safe_payload(self, event) -> dict:
        return {
            "topic": event.topic,
            "source": event.source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": event.payload,
        }

    def append_log(self, event) -> None:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        path = os.path.join(
            self.config.log_directory,
            f"roadguard-{day}.jsonl",
        )
        with open(path, "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(self.safe_payload(event), sort_keys=True) + "\n")

    def send_dashboard(self, event) -> bool:
        if not self.config.dashboard_http_url:
            return False
        try:
            body = json.dumps(self.safe_payload(event)).encode("utf-8")
            request = urllib.request.Request(
                self.config.dashboard_http_url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=2):
                return True
        except Exception:
            return False

    def lcd_summary(self) -> str:
        sensor = self._latest.get("sensor_readings", {})
        risk = self._latest.get("risk_assessment", {})
        drowsiness = self._latest.get("drowsiness", {})
        return (
            f"R:{risk.get('category', 'UNKNOWN')[:3]} "
            f"D:{drowsiness.get('state', 'UNKNOWN')[:8]}"
        )

    def _run(self) -> None:
        while not self._stop.is_set():
            for topic, queue in self._topics.items():
                if queue.empty():
                    continue
                event = queue.get_nowait()
                self._latest[topic] = event.payload
                self.append_log(event)
                self.send_dashboard(event)
                self.mqtt.publish(self.safe_payload(event))
                if event.topic in {"drowsiness", "risk_assessment"}:
                    print(self.lcd_summary())
            sleep(0.1)
