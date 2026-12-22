import ujson
import urequests
import network
import time
import struct
from machine import ADC, Pin, I2C
from roadguard_config import DEVICE_ID, FIRMWARE_VERSION, SERVER_URL, WIFI_PASSWORD, WIFI_SSID


MIN_VALID_EPOCH = 1704067200

TRIG_PIN = 23
ECHO_PIN = 19
LDR_PIN = 34
BUZZER_PIN = 25
RED_LED_PIN = 26
GREEN_LED_PIN = 27
AMBER_LED_PIN = 18
VIBRATION_PIN = 32
CANCEL_PIN = 33


trig = Pin(TRIG_PIN, Pin.OUT)
echo = Pin(ECHO_PIN, Pin.IN)
ldr = ADC(Pin(LDR_PIN))
ldr.atten(ldr.ATTN_11DB)
buzzer = Pin(BUZZER_PIN, Pin.OUT, value=0)
red_led = Pin(RED_LED_PIN, Pin.OUT, value=0)
green_led = Pin(GREEN_LED_PIN, Pin.OUT, value=1)
amber_led = Pin(AMBER_LED_PIN, Pin.OUT, value=0)
vibration_sensor = Pin(VIBRATION_PIN, Pin.IN, Pin.PULL_UP)
cancel_button = Pin(CANCEL_PIN, Pin.IN, Pin.PULL_UP)
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)
MPU_ADDR = 0x68
ACCEL_OFFSET = [0, 0, 0]
GYRO_OFFSET = [0, 0, 0]


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        deadline = time.ticks_add(time.ticks_ms(), 15000)
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), deadline) > 0:
                red_led.value(1)
                green_led.value(0)
                return False
            time.sleep_ms(250)
    green_led.value(1)
    return True


def sync_clock():
    try:
        import ntptime
        ntptime.settime()
        if time.time() < MIN_VALID_EPOCH:
            raise RuntimeError("NTP returned an invalid system time")
        return True
    except Exception as error:
        print("Clock synchronization failed:", error)
        red_led.value(1)
        green_led.value(0)
        return False


def read_ultrasonic_cm():
    trig.value(0)
    time.sleep_us(2)
    trig.value(1)
    time.sleep_us(10)
    trig.value(0)
    timeout = time.ticks_add(time.ticks_us(), 30000)
    while echo.value() == 0:
        if time.ticks_diff(time.ticks_us(), timeout) > 0:
            return None
    start = time.ticks_us()
    timeout = time.ticks_add(start, 30000)
    while echo.value() == 1:
        if time.ticks_diff(time.ticks_us(), timeout) > 0:
            return None
    elapsed_us = time.ticks_diff(time.ticks_us(), start)
    distance = elapsed_us / 58.0
    if 2.0 <= distance <= 400.0:
        return round(distance, 1)
    return None


def init_mpu6050():
    try:
        i2c.writeto_mem(MPU_ADDR, 0x6B, b'\x00')
        identity = i2c.readfrom_mem(MPU_ADDR, 0x75, 1)
        return identity[0] in (0x68, 0x70, 0x98)
    except Exception:
        return False


def read_mpu6050_raw():
    try:
        data = i2c.readfrom_mem(MPU_ADDR, 0x3B, 14)
        values = struct.unpack(">hhhhhhh", data)
        return {
            "accel": values[0:3],
            "temperature": values[3],
            "gyro": values[4:7],
        }
    except Exception:
        return None


def calibrate_mpu6050(samples=100):
    accel = [0, 0, 0]
    gyro = [0, 0, 0]
    valid = 0
    for _ in range(samples):
        raw = read_mpu6050_raw()
        if raw:
            valid += 1
            for index in range(3):
                accel[index] += raw["accel"][index] / 16384.0
                gyro[index] += raw["gyro"][index] / 131.0
        time.sleep_ms(20)
    if valid == 0:
        return False
    ACCEL_OFFSET[:] = [
        accel[0] / valid,
        accel[1] / valid,
        (accel[2] / valid) - 1.0,
    ]
    GYRO_OFFSET[:] = [gyro[index] / valid for index in range(3)]
    return True


def read_mpu6050_calibrated():
    raw = read_mpu6050_raw()
    if raw is None:
        return None, False
    acceleration = {
        "x_g": round(raw["accel"][0] / 16384.0 - ACCEL_OFFSET[0], 3),
        "y_g": round(raw["accel"][1] / 16384.0 - ACCEL_OFFSET[1], 3),
        "z_g": round(raw["accel"][2] / 16384.0 - ACCEL_OFFSET[2], 3),
    }
    gyroscope = {
        "x_dps": round(raw["gyro"][0] / 131.0 - GYRO_OFFSET[0], 2),
        "y_dps": round(raw["gyro"][1] / 131.0 - GYRO_OFFSET[1], 2),
        "z_dps": round(raw["gyro"][2] / 131.0 - GYRO_OFFSET[2], 2),
    }
    return {"acceleration": acceleration, "gyroscope": gyroscope}, True


mpu_ready = init_mpu6050()
if mpu_ready:
    calibrate_mpu6050()

clock_synced = False
while True:
    vibration_detected = vibration_sensor.value() == 0
    if cancel_button.value() == 0:
        try:
            urequests.post(SERVER_URL.replace("/api/sensors/readings", "/api/intelligence/e1/cancel"),
                           data="{}", headers={"Content-Type": "application/json"}).close()
        except Exception as error:
            print("Cancellation upload failed:", error)
    distance = read_ultrasonic_cm()
    ldr_raw = ldr.read()
    mpu_data = None
    if mpu_ready:
        mpu_data, mpu_valid = read_mpu6050_calibrated()
    else:
        mpu_valid = False
    timestamp = int(time.time()) if clock_synced else 0
    payload = {
        "device_id": DEVICE_ID,
        "timestamp": timestamp,
        "sequence_number": timestamp,
        "firmware_version": FIRMWARE_VERSION,
        "ultrasonic": {"distance_cm": distance} if distance is not None else None,
        "acceleration": mpu_data["acceleration"] if mpu_data else None,
        "gyroscope": mpu_data["gyroscope"] if mpu_data else None,
        "ldr_raw": ldr_raw,
        "vibration": vibration_detected,
        "gps": None,
        "dht11": None,
        "rain_detected": None,
        "sensor_validity": {
            "ultrasonic": distance is not None,
            "mpu6050_accel": mpu_valid,
            "mpu6050_gyro": mpu_valid,
            "ldr": 0 <= ldr_raw <= 4095,
            "vibration": True,
            "gps": False,
            "dht11": False,
            "rain": False,
        },
    }
    if connect_wifi():
        if not clock_synced:
            clock_synced = sync_clock()
        if clock_synced:
            payload["timestamp"] = int(time.time())
            payload["sequence_number"] = payload["timestamp"]
            response = None
            try:
                response = urequests.post(
                    SERVER_URL,
                    data=ujson.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                if response.status_code < 200 or response.status_code >= 300:
                    print("Sensor upload rejected:", response.status_code)
                    red_led.value(1)
                    green_led.value(0)
                else:
                    red_led.value(0)
                    green_led.value(1)
            except Exception as error:
                print("Sensor upload failed:", error)
                red_led.value(1)
                green_led.value(0)
            finally:
                if response is not None:
                    response.close()
        else:
            red_led.value(1)
            green_led.value(0)
    time.sleep(2)
