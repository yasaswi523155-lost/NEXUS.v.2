from __future__ import annotations

from dataclasses import dataclass, field
from queue import Queue
from threading import Lock
from time import monotonic
from typing import Callable, Dict, Iterable
import os


@dataclass(frozen=True)
class HardwareConfig:
    esp32_serial_port: str = os.getenv("ROADGUARD_SERIAL_PORT", "")
    esp32_baud: int = int(os.getenv("ROADGUARD_SERIAL_BAUD", "115200"))
    esp32_http_url: str = os.getenv("ROADGUARD_ESP32_HTTP_URL", "")
    dashboard_camera_index: int = int(os.getenv("ROADGUARD_DRIVER_CAMERA", "0"))
    gantry_camera_index: int = int(os.getenv("ROADGUARD_GANTRY_CAMERA", "1"))
    low_light_threshold: int = int(os.getenv("ROADGUARD_LOW_LIGHT", "800"))
    ultrasonic_stop_cm: float = float(os.getenv("ROADGUARD_STOP_CM", "30"))
    ultrasonic_warning_cm: float = float(os.getenv("ROADGUARD_WARNING_CM", "80"))
    enable_gpio: bool = os.getenv("ROADGUARD_ENABLE_GPIO", "false").lower() == "true"
    enable_simulation: bool = os.getenv("ROADGUARD_ENABLE_SIMULATION", "false").lower() == "true"
    model_directory: str = os.getenv("ROADGUARD_MODEL_DIR", "models")
    log_directory: str = os.getenv("ROADGUARD_LOG_DIR", "logs")
    lcd_i2c_address: int = int(os.getenv("ROADGUARD_LCD_I2C_ADDRESS", "0x27"), 0)
    buzzer_gpio: int = int(os.getenv("ROADGUARD_BUZZER_GPIO", "25"))
    red_led_gpio: int = int(os.getenv("ROADGUARD_RED_LED_GPIO", "26"))
    amber_led_gpio: int = int(os.getenv("ROADGUARD_AMBER_LED_GPIO", "18"))
    green_led_gpio: int = int(os.getenv("ROADGUARD_GREEN_LED_GPIO", "27"))
    dashboard_http_url: str = os.getenv("ROADGUARD_DASHBOARD_HTTP_URL", "")
    mqtt_broker: str = os.getenv("ROADGUARD_MQTT_BROKER", "")
    mqtt_port: int = int(os.getenv("ROADGUARD_MQTT_PORT", "1883"))
    mqtt_topic: str = os.getenv("ROADGUARD_MQTT_TOPIC", "roadguard/telemetry")
    gps_serial_port: str = os.getenv("ROADGUARD_GPS_SERIAL_PORT", "")
    gps_baud: int = int(os.getenv("ROADGUARD_GPS_BAUD", "9600"))


@dataclass
class Telemetry:
    topic: str
    timestamp: float
    payload: dict
    source: str


class EventBus:
    def __init__(self) -> None:
        self._queues: Dict[str, list[Queue]] = {}
        self._lock = Lock()

    def subscribe(self, topic: str) -> Queue:
        queue: Queue = Queue()
        with self._lock:
            self._queues.setdefault(topic, []).append(queue)
        return queue

    def publish(self, topic: str, payload: dict, source: str) -> Telemetry:
        event = Telemetry(topic, monotonic(), payload, source)
        with self._lock:
            queues = list(self._queues.get(topic, []))
        for queue in queues:
            queue.put(event)
        return event
