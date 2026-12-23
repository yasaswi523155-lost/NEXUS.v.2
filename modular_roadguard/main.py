from __future__ import annotations

import signal
import threading

try:
    from .config_and_bus import EventBus, HardwareConfig
    from .module_1_gantry_sensing import GantrySensing
    from .module_2_track_and_vehicle import TrackAndVehicle
    from .module_3_accident_risk import AccidentRiskEngine
    from .module_4_drowsiness_monitoring import DrowsinessMonitor
    from .module_5_privacy_telemetry import PrivacyTelemetry
    from .hardware_gpio import GPIOOutputs, LCD1602
    from .hardware_mqtt_gps import GPSReader
except ImportError:
    from config_and_bus import EventBus, HardwareConfig
    from module_1_gantry_sensing import GantrySensing
    from module_2_track_and_vehicle import TrackAndVehicle
    from module_3_accident_risk import AccidentRiskEngine
    from module_4_drowsiness_monitoring import DrowsinessMonitor
    from module_5_privacy_telemetry import PrivacyTelemetry
    from hardware_gpio import GPIOOutputs, LCD1602
    from hardware_mqtt_gps import GPSReader


class RoadGuardSystem:
    def __init__(self) -> None:
        self.config = HardwareConfig()
        self.bus = EventBus()
        self.m1 = GantrySensing(self.bus, self.config)
        self.m2 = TrackAndVehicle(self.bus, self.config)
        self.m3 = AccidentRiskEngine(self.bus, self.config)
        self.m4 = DrowsinessMonitor(self.bus, self.config)
        self.m5 = PrivacyTelemetry(self.bus, self.config)
        self._stop = threading.Event()
        self.gpio = GPIOOutputs(self.config.enable_gpio, {
            "buzzer": self.config.buzzer_gpio,
            "red": self.config.red_led_gpio,
            "amber": self.config.amber_led_gpio,
            "green": self.config.green_led_gpio,
        })
        self.gps = GPSReader(
            self.bus,
            self.config.gps_serial_port,
            self.config.gps_baud,
        )
        self.lcd = LCD1602(
            self.config.enable_gpio,
            self.config.lcd_i2c_address,
        )

    def start(self) -> None:
        self.m5.start()
        self.m1.start()
        self.m2.start()
        self.m4.start()
        self.gps.start()
        self._bridge_thread = threading.Thread(target=self._bridge, daemon=True)
        self._bridge_thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.m1.stop()
        self.m2.stop()
        self.m4.stop()
        self.m5.stop()
        self.gps.stop()
        self.gpio.cleanup()
        if hasattr(self, "_bridge_thread"):
            self._bridge_thread.join(timeout=2)

    def _bridge(self) -> None:
        sensor_queue = self.bus.subscribe("sensor_readings")
        drowsy_queue = self.bus.subscribe("drowsiness")
        vehicle_queue = self.bus.subscribe("vehicle_detections")
        latest_sensor = {}
        latest_drowsiness = {}
        latest_detection = {}
        while not self._stop.is_set():
            if not sensor_queue.empty():
                latest_sensor = sensor_queue.get_nowait().payload
                risk = self.m3.assess(latest_sensor, latest_drowsiness, latest_detection)
                self.bus.publish("risk_assessment", risk, "module_3")
                control = self.m2.control_outputs(latest_sensor.get("ultrasonic_cm"))
                self.bus.publish("traffic_control", control, "module_2")
                self.gpio.apply_traffic(control)
                self.gpio.alert(
                    risk["category"] == "HIGH"
                    or latest_drowsiness.get("state") == "CRITICAL_DROWSINESS"
                )
                self.lcd.write(
                    f"Risk:{risk['category']}",
                    f"D:{latest_drowsiness.get('state', 'UNKNOWN')[:12]}",
                )
            if not drowsy_queue.empty():
                latest_drowsiness = drowsy_queue.get_nowait().payload
            if not vehicle_queue.empty():
                latest_detection = vehicle_queue.get_nowait().payload
            self._stop.wait(0.1)


def main() -> None:
    system = RoadGuardSystem()
    signal.signal(signal.SIGINT, lambda *_: system.stop())
    system.start()
    print("NEXUS modular system started. No hardware output is enabled.")
    try:
        while True:
            system._stop.wait(1)
    except KeyboardInterrupt:
        system.stop()


if __name__ == "__main__":
    main()
