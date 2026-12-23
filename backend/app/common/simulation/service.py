import random
import threading
from datetime import datetime, timezone

from backend.app.common.simulation.sensor_generator import SCENARIOS, generate_reading
from backend.app.common.state import RuntimeState


class SimulationService:
    def __init__(self, state: RuntimeState) -> None:
        self.state = state
        self._stop = threading.Event()
        self._thread = None
        self._rng = random.Random()
        self._event_id = 0

    def start(self) -> dict:
        if self._thread and self._thread.is_alive():
            if self._stop.is_set():
                self._stop.clear()
                self.state.update("simulation", {"running": True, "paused": False})
            return self.status()
        self._stop.clear()
        self.state.update("simulation", {"running": True, "paused": False})
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self.state.add_event("simulation_started", {"scenario": self.status()["scenario"]}, "simulation")
        return self.status()

    def stop(self) -> dict:
        self._stop.set()
        self.state.update("simulation", {"running": False, "paused": False})
        self.state.add_event("simulation_stopped", {}, "simulation")
        return self.status()

    def pause(self) -> dict:
        self.state.update("simulation", {"paused": True})
        self.state.add_event("simulation_paused", {}, "simulation")
        return self.status()

    def resume(self) -> dict:
        self.state.update("simulation", {"paused": False})
        self.state.add_event("simulation_resumed", {}, "simulation")
        return self.status()

    def set_scenario(self, scenario: str) -> dict:
        normalized = scenario.upper()
        if normalized == "RANDOM_MODE":
            self.state.update("simulation", {"scenario": normalized, "manual": False})
            self.state.add_event("scenario_changed", {"scenario": normalized}, "simulation")
            return self.status()
        if normalized not in SCENARIOS and normalized != "MANUAL_MODE":
            raise ValueError("Unknown scenario")
        self.state.update("simulation", {
            "scenario": normalized,
            "manual": normalized == "MANUAL_MODE",
        })
        self.state.add_event("scenario_changed", {"scenario": normalized}, "simulation")
        return self.status()

    def set_manual(self, reading: dict) -> dict:
        if not isinstance(reading, dict):
            raise ValueError("Manual reading must be an object")
        normalized = self._normalize_manual(reading)
        self.state.update("simulation", {"scenario": "MANUAL_MODE", "manual": True})
        demo = self._build_demo_state(normalized, "NORMAL_ROAD")
        self.state.update("sensor", {
            **normalized,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "speed_kmh": demo["speed_kmh"],
        })
        self.state.update("demo", demo)
        self.state.add_event("manual_values_updated", {"source": "SIMULATED_SENSOR"}, "simulation")
        return self.status()

    def reset(self) -> dict:
        self.stop()
        self.state.update("simulation", {
            "running": False,
            "paused": False,
            "scenario": "NORMAL_ROAD",
            "speed_hz": 1.0,
            "manual": False,
        })
        self.state.update("sensor", {})
        self.state.update("demo", {
            "driver_status": "UNKNOWN",
            "speed_kmh": None,
            "risk": {"score": 0, "category": "UNKNOWN", "breakdown": {}},
            "objects": [],
            "alerts": [],
            "history": [],
        })
        self.state.add_event("simulation_reset", {}, "simulation")
        return self.status()

    def demo_status(self) -> dict:
        snapshot = self.state.snapshot()
        return {
            "mode": "DEMO MODE",
            "simulation": snapshot["simulation"],
            "sensor": snapshot["sensor"],
            "demo": snapshot["demo"],
            "camera": snapshot["camera"],
            "drowsiness": snapshot["drowsiness"],
            "events": snapshot["events"],
        }

    def set_demo_alert_status(self, alert_id: int, status: str) -> dict:
        snapshot = self.state.snapshot()["demo"]
        alerts = snapshot["alerts"]
        for alert in alerts:
            if alert["id"] == alert_id:
                alert["status"] = status
                self.state.update("demo", {"alerts": alerts})
                return alert
        raise ValueError("Demo alert not found")

    def _build_demo_state(self, sensor: dict, scenario: str) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        speed = self._rng.uniform(25, 70)
        if scenario in {"EMERGENCY", "SUDDEN_BRAKING"}:
            speed = self._rng.uniform(80, 125)
        if scenario == "HEAVY_TRAFFIC":
            speed = self._rng.uniform(5, 35)
        if scenario == "SENSOR_FAILURE":
            sensor["ultrasonic_cm"] = None
            sensor["source"] = "SIMULATED_SENSOR"
        driver = (
            "DROWSY" if scenario == "DROWSY_DRIVING"
            else "WARNING" if scenario in {"EMERGENCY", "MULTIPLE_RISK_CONDITIONS"}
            else self._rng.choices(
                ["NORMAL", "WARNING", "DROWSY"], weights=[88, 10, 2]
            )[0]
        )
        gyro = max(abs(sensor["gyro_x"]), abs(sensor["gyro_y"]), abs(sensor["gyro_z"]))
        distance = sensor["ultrasonic_cm"]
        breakdown = {
            "fatigue": 95 if driver == "DROWSY" else 55 if driver == "WARNING" else 5,
            "speed": 90 if speed > 110 else 60 if speed > 90 else 15 if speed > 70 else 0,
            "obstacle": 100 if distance is not None and distance <= 15 else 75 if distance is not None and distance <= 35 else 35 if distance is not None and distance <= 80 else 0,
            "road": 80 if sensor["ldr_class"] == "DARK" else 40 if sensor["ldr_class"] == "LOW_LIGHT" else 5,
            "movement": 90 if gyro > 70 else 55 if gyro > 35 else 5,
        }
        score = round(
            breakdown["fatigue"] * 0.25
            + breakdown["speed"] * 0.20
            + breakdown["obstacle"] * 0.25
            + breakdown["road"] * 0.15
            + breakdown["movement"] * 0.15
        )
        category = (
            "CRITICAL" if score > 75 else "HIGH" if score > 50
            else "MODERATE" if score > 25 else "LOW"
        )
        category_pool = {
            "PEDESTRIAN_CROSSING": ("Pedestrian",),
            "ANIMAL_CROSSING": ("Dog", "Cattle"),
            "HEAVY_TRAFFIC": ("Car", "Bus", "Truck"),
        }.get(scenario, ())
        objects = [
            {
                "category": name,
                "count": self._rng.randint(1, 2),
                "confidence": round(self._rng.uniform(0.72, 0.97), 2),
                "risk": "HIGH" if name in {"Pedestrian", "Dog", "Cattle"} else "LOW",
                "simulated": True,
            }
            for name in category_pool
        ]
        previous = self.state.snapshot()["demo"]
        alerts = list(previous["alerts"])
        conditions = []
        if driver == "DROWSY":
            conditions.append(("Drowsiness", "CRITICAL"))
        if distance is not None and distance <= 35:
            conditions.append(("Nearby obstacle", "HIGH"))
        if score > 75:
            conditions.append(("Critical risk", "CRITICAL"))
        active_titles = {
            item["title"]
            for item in alerts
            if item["status"] in {"ACTIVE", "ACKNOWLEDGED"}
        }
        recent_titles = {
            item["title"]
            for item in alerts
            if (datetime.now(timezone.utc) - datetime.fromisoformat(item["timestamp"])).total_seconds() < 30
        }
        for title, severity in conditions:
            if title not in active_titles and title not in recent_titles:
                self._event_id += 1
                alerts.append({
                    "id": self._event_id,
                    "title": title,
                    "severity": severity,
                    "status": "ACTIVE",
                    "source": "DEMO SIMULATION",
                    "timestamp": now,
                    "description": "Generated by the shared demo simulation.",
                    "simulated": True,
                })
        alerts = alerts[-50:]
        self._event_id += 1
        event = {
            "id": self._event_id,
            "timestamp": now,
            "category": "simulation_tick",
            "source": "DEMO SIMULATION",
            "status": "SIMULATED",
            "severity": category,
            "description": f"{scenario}: risk {score}/100, driver {driver}.",
            "risk_score": score,
            "risk_category": category,
            "speed_kmh": round(speed, 1),
            "obstacle_cm": distance,
            "ldr_raw": sensor["ldr_raw"],
            "driver_status": driver,
            "blink_count": self.state.snapshot()["drowsiness"]["blink_count"],
        }
        history = (previous["history"] + [event])[-100:]
        self.state.add_event("demo_update", {"scenario": scenario, "risk": score}, "simulation")
        return {
            "driver_status": driver,
            "speed_kmh": round(speed, 1),
            "risk": {"score": score, "category": category, "breakdown": breakdown},
            "objects": objects,
            "alerts": alerts,
            "history": history,
        }

    def generate(self) -> dict:
        simulation = self.state.snapshot()["simulation"]
        scenario = simulation["scenario"]
        if scenario == "RANDOM_MODE":
            scenario = self._rng.choice(SCENARIOS)
        reading = generate_reading(scenario, self._rng).as_dict()
        demo = self._build_demo_state(reading, scenario)
        self.state.update("sensor", {
            **reading,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "speed_kmh": demo["speed_kmh"],
            "source": "SIMULATED_SENSOR",
        })
        self.state.update("demo", demo)
        return reading

    def set_speed(self, speed_hz: float) -> dict:
        speed = max(0.2, min(10.0, float(speed_hz)))
        self.state.update("simulation", {"speed_hz": speed})
        return self.status()

    def status(self) -> dict:
        snapshot = self.state.snapshot()
        return {**snapshot["simulation"], "sensor": snapshot["sensor"]}

    def _normalize_manual(self, reading: dict) -> dict:
        distance = float(reading["ultrasonic_cm"])
        ldr = int(reading["ldr_raw"])
        if not 2 <= distance <= 400:
            raise ValueError("ultrasonic_cm must be between 2 and 400")
        if not 0 <= ldr <= 4095:
            raise ValueError("ldr_raw must be between 0 and 4095")
        accel = reading.get("acceleration", {})
        gyro = reading.get("gyroscope", {})
        values = {
            "ultrasonic_cm": distance,
            "accel_x": float(accel.get("x", 0.0)),
            "accel_y": float(accel.get("y", 0.0)),
            "accel_z": float(accel.get("z", 1.0)),
            "gyro_x": float(gyro.get("x", 0.0)),
            "gyro_y": float(gyro.get("y", 0.0)),
            "gyro_z": float(gyro.get("z", 0.0)),
            "ldr_raw": ldr,
            "ldr_class": "DAYLIGHT" if ldr >= 2200 else "LOW_LIGHT" if ldr >= 800 else "DARK",
            "source": "SIMULATED_SENSOR",
        }
        return values

    def _run(self) -> None:
        while not self._stop.is_set():
            snapshot = self.state.snapshot()
            if not snapshot["simulation"]["paused"] and not snapshot["simulation"]["manual"]:
                self.generate()
            speed = snapshot["simulation"]["speed_hz"]
            self._stop.wait(1.0 / speed)
