import random
from dataclasses import dataclass


SCENARIOS = (
    "NORMAL_ROAD",
    "HEAVY_TRAFFIC",
    "OBSTACLE_NEARBY",
    "SUDDEN_BRAKING",
    "LOW_LIGHT",
    "DARK_ROAD",
    "HIGH_VIBRATION",
    "MULTIPLE_RISK_CONDITIONS",
    "DROWSY_DRIVING",
    "PEDESTRIAN_CROSSING",
    "ANIMAL_CROSSING",
    "SENSOR_FAILURE",
    "EMERGENCY",
)


@dataclass
class SensorReading:
    ultrasonic_cm: float
    accel_x: float
    accel_y: float
    accel_z: float
    gyro_x: float
    gyro_y: float
    gyro_z: float
    ldr_raw: int
    ldr_class: str
    source: str = "SIMULATED_SENSOR"

    def as_dict(self) -> dict:
        return {
            "ultrasonic_cm": round(self.ultrasonic_cm, 1),
            "accel_x": round(self.accel_x, 3),
            "accel_y": round(self.accel_y, 3),
            "accel_z": round(self.accel_z, 3),
            "gyro_x": round(self.gyro_x, 2),
            "gyro_y": round(self.gyro_y, 2),
            "gyro_z": round(self.gyro_z, 2),
            "ldr_raw": self.ldr_raw,
            "ldr_class": self.ldr_class,
            "source": self.source,
        }


def generate_reading(scenario: str, rng: random.Random | None = None) -> SensorReading:
    rng = rng or random
    distance = rng.uniform(180.0, 280.0)
    accel = [rng.uniform(-0.25, 0.25) for _ in range(2)]
    accel_z = rng.uniform(0.95, 1.05)
    gyro = [rng.uniform(-4.0, 4.0) for _ in range(3)]
    ldr = rng.randint(2600, 4095)
    light = "DAYLIGHT"

    if scenario == "HEAVY_TRAFFIC":
        distance = rng.uniform(70.0, 120.0)
    elif scenario == "OBSTACLE_NEARBY":
        distance = rng.uniform(12.0, 35.0)
    elif scenario == "SUDDEN_BRAKING":
        distance = rng.uniform(35.0, 70.0)
        accel = [rng.uniform(-2.5, -1.2), rng.uniform(-0.5, 0.5)]
    elif scenario == "LOW_LIGHT":
        distance = rng.uniform(130.0, 220.0)
        ldr = rng.randint(800, 2199)
        light = "LOW_LIGHT"
    elif scenario == "DARK_ROAD":
        distance = rng.uniform(100.0, 180.0)
        ldr = rng.randint(0, 799)
        light = "DARK"
    elif scenario == "HIGH_VIBRATION":
        distance = rng.uniform(100.0, 220.0)
        gyro = [rng.uniform(-90.0, 90.0) for _ in range(3)]
    elif scenario == "MULTIPLE_RISK_CONDITIONS":
        distance = rng.uniform(12.0, 45.0)
        ldr = rng.randint(0, 799)
        light = "DARK"
        accel = [rng.uniform(-2.5, -1.0), rng.uniform(-0.8, 0.8)]
        gyro = [rng.uniform(-100.0, 100.0) for _ in range(3)]
    elif scenario == "DROWSY_DRIVING":
        distance = rng.uniform(35.0, 80.0)
        accel = [rng.uniform(-1.6, -0.5), rng.uniform(-0.3, 0.3)]
    elif scenario == "PEDESTRIAN_CROSSING":
        distance = rng.uniform(10.0, 30.0)
    elif scenario == "ANIMAL_CROSSING":
        distance = rng.uniform(10.0, 30.0)
    elif scenario == "SENSOR_FAILURE":
        distance = rng.uniform(180.0, 280.0)
    elif scenario == "EMERGENCY":
        distance = rng.uniform(2.0, 18.0)
        accel = [rng.uniform(-4.0, -2.0), rng.uniform(-0.8, 0.8)]
        gyro = [rng.uniform(-120.0, 120.0) for _ in range(3)]

    if ldr >= 2200:
        light = "DAYLIGHT"
    elif ldr >= 800:
        light = "LOW_LIGHT"
    else:
        light = "DARK"

    return SensorReading(
        ultrasonic_cm=distance,
        accel_x=accel[0],
        accel_y=accel[1],
        accel_z=accel_z,
        gyro_x=gyro[0],
        gyro_y=gyro[1],
        gyro_z=gyro[2],
        ldr_raw=ldr,
        ldr_class=light,
    )
