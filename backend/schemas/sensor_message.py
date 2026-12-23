from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class UltrasonicSensor(BaseModel):
    distance_cm: float = Field(ge=2.0, le=400.0)


class Mpu6050Acceleration(BaseModel):
    x_g: float = Field(ge=-16.0, le=16.0)
    y_g: float = Field(ge=-16.0, le=16.0)
    z_g: float = Field(ge=-16.0, le=16.0)


class Mpu6050Gyroscope(BaseModel):
    x_dps: float = Field(ge=-250.0, le=250.0)
    y_dps: float = Field(ge=-250.0, le=250.0)
    z_dps: float = Field(ge=-250.0, le=250.0)


class SensorValidity(BaseModel):
    ultrasonic: bool
    mpu6050_accel: bool
    mpu6050_gyro: bool
    ldr: bool
    vibration: bool = False
    gps: bool = False
    dht11: bool = False
    rain: bool = False


class GpsPosition(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    speed_kmh: float | None = Field(default=None, ge=0.0, le=500.0)
    accuracy_m: float | None = Field(default=None, ge=0.0)


class Dht11Reading(BaseModel):
    temperature_c: float = Field(ge=-40.0, le=125.0)
    humidity_percent: float = Field(ge=0.0, le=100.0)


class Esp32SensorMessage(BaseModel):
    device_id: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    sequence_number: int = Field(ge=0)
    firmware_version: str = Field(min_length=1, max_length=32)
    ultrasonic: UltrasonicSensor | None = None
    acceleration: Mpu6050Acceleration | None = None
    gyroscope: Mpu6050Gyroscope | None = None
    ldr_raw: int | None = Field(default=None, ge=0, le=4095)
    vibration: bool | None = None
    gps: GpsPosition | None = None
    dht11: Dht11Reading | None = None
    rain_detected: bool | None = None
    sensor_validity: SensorValidity

    @field_validator("device_id")
    @classmethod
    def no_whitespace_device_id(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("device_id must not contain surrounding whitespace")
        return value
