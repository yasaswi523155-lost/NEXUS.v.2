from modular_roadguard.config_and_bus import EventBus, HardwareConfig
from modular_roadguard.module_1_gantry_sensing import GantrySensing
from modular_roadguard.module_3_accident_risk import AccidentRiskEngine
from modular_roadguard.module_4_drowsiness_monitoring import DrowsinessMonitor
from modular_roadguard.module_2_track_and_vehicle import evaluate_vehicle_boxes
from modular_roadguard.hardware_mqtt_gps import parse_gps_line, parse_nmea_coordinate
from modular_roadguard.hardware_mpu6050 import MPU6050
from modular_roadguard.hardware_gpio import GPIOOutputs


def test_event_bus_delivers_structured_payload():
    bus = EventBus()
    queue = bus.subscribe("sensor_readings")
    bus.publish("sensor_readings", {"ldr_raw": 500}, "test")
    event = queue.get_nowait()
    assert event.topic == "sensor_readings"
    assert event.payload["ldr_raw"] == 500


def test_m1_rejects_invalid_and_duplicate_sensor_values():
    bus = EventBus()
    module = GantrySensing(bus, HardwareConfig())
    message = {
        "device_id": "esp32-1",
        "timestamp": "2026-12-11T20:00:00Z",
        "sequence_number": 1,
        "ldr_raw": 700,
    }
    assert module.ingest_json(message) is True
    assert module.ingest_json(message) is False
    assert module.normalize({**message, "ldr_raw": 5000}) is None


def test_m3_returns_explainable_risk_without_probability_claim():
    bus = EventBus()
    engine = AccidentRiskEngine(bus, HardwareConfig())
    result = engine.assess({
        "ultrasonic_cm": 20,
        "visibility_status": "LOW_LIGHT",
    })
    assert result["category"] == "MEDIUM"
    assert result["probability_claim"] is False
    assert result["reasons"]


def test_m4_calculates_eye_aspect_ratio():
    points = [(0, 0), (0, 1), (0, 1), (2, 0), (0, 2), (0, 2)]
    ear = DrowsinessMonitor.ear(points)
    assert ear > 0


def test_gps_nmea_parser_rejects_missing_fix():
    assert parse_gps_line("$GPGGA,,,,,,0,,,,,,,") is None


def test_gps_coordinate_parser():
    assert parse_nmea_coordinate("4807.038", "N") == 48.1173
    assert parse_nmea_coordinate("01131.000", "E") == 11.5166667


def test_vehicle_box_evaluation():
    expected = [{"x": 10, "y": 10, "width": 20, "height": 20}]
    predicted = [{"x": 11, "y": 11, "width": 20, "height": 20}]
    metrics = evaluate_vehicle_boxes(predicted, expected)
    assert metrics["true_positives"] == 1
    assert metrics["precision"] == 1.0


class FakeI2C:
    def readfrom_mem(self, address, register, length):
        if register == 0x75:
            return bytes((0x68,))
        return bytes(14)
    def writeto_mem(self, address, register, data):
        return None


def test_mpu6050_initialization_and_disconnected_state():
    sensor = MPU6050(FakeI2C())
    assert sensor.initialize() is True
    sensor = MPU6050(object())
    assert sensor.initialize() is False


def test_gpio_is_safe_when_disabled():
    outputs = GPIOOutputs(False, {"red": 26})
    assert outputs.set("red", True) is False
    outputs.cleanup()


def test_m1_disconnected_without_telemetry_source():
    bus = EventBus()
    module = GantrySensing(bus, HardwareConfig())
    queue = bus.subscribe("hardware_status")
    module.start()
    import time
    time.sleep(1.2)
    module.stop()
    assert not queue.empty()
