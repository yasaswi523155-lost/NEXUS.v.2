from __future__ import annotations

import struct
from time import sleep


MPU6050_ADDR = 0x68
WHO_AM_I = 0x75
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B


class MPU6050:
    def __init__(self, i2c, address: int = MPU6050_ADDR) -> None:
        self.i2c = i2c
        self.address = address
        self.accel_offset = (0.0, 0.0, 0.0)
        self.gyro_offset = (0.0, 0.0, 0.0)

    def read_byte(self, register: int) -> int:
        return self.i2c.readfrom_mem(self.address, register, 1)[0]

    def write_byte(self, register: int, value: int) -> None:
        self.i2c.writeto_mem(self.address, register, bytes((value,)))

    def initialize(self) -> bool:
        try:
            identity = self.read_byte(WHO_AM_I)
            if identity not in (0x68, 0x70, 0x98):
                return False
            self.write_byte(PWR_MGMT_1, 0)
            return True
        except Exception:
            return False

    def read_raw(self) -> dict | None:
        try:
            data = self.i2c.readfrom_mem(self.address, ACCEL_XOUT_H, 14)
            values = struct.unpack(">hhhhhhh", data[:14])
            return {
                "accel": values[0:3],
                "temperature": values[3],
                "gyro": values[4:7],
            }
        except Exception:
            return None

    def read_calibrated(self) -> dict | None:
        raw = self.read_raw()
        if raw is None:
            return None
        ax, ay, az = raw["accel"]
        gx, gy, gz = raw["gyro"]
        return {
            "accel_g": (
                (ax / 16384.0) - self.accel_offset[0],
                (ay / 16384.0) - self.accel_offset[1],
                (az / 16384.0) - self.accel_offset[2],
            ),
            "gyro_dps": (
                (gx / 131.0) - self.gyro_offset[0],
                (gy / 131.0) - self.gyro_offset[1],
                (gz / 131.0) - self.gyro_offset[2],
            ),
            "temperature_c": raw["temperature"] / 340.0 + 36.53,
        }

    def calibrate(self, samples: int = 100, delay: float = 0.02) -> dict:
        accel = [[], [], []]
        gyro = [[], [], []]
        count = 0
        for _ in range(samples):
            raw = self.read_raw()
            if raw is not None:
                count += 1
                for index, value in enumerate(raw["accel"]):
                    accel[index].append(value / 16384.0)
                for index, value in enumerate(raw["gyro"]):
                    gyro[index].append(value / 131.0)
            sleep(delay)
        if count == 0:
            raise RuntimeError("MPU6050 returned no calibration samples")
        accel_means = tuple(sum(values) / len(values) for values in accel)
        gyro_means = tuple(sum(values) / len(values) for values in gyro)
        self.accel_offset = (accel_means[0], accel_means[1], accel_means[2] - 1.0)
        self.gyro_offset = gyro_means
        return {
            "valid_samples": count,
            "accel_offset_g": self.accel_offset,
            "gyro_offset_dps": self.gyro_offset,
        }
