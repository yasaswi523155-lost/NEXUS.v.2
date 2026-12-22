# ESP32 Hardware Connections

ESP32 GPIO is 3.3 V logic. Never connect the 5 V HC-SR04 Echo pin directly to GPIO 19.

## Pins

| Component | ESP32 pin | Notes |
|---|---|---|
| HC-SR04 TRIG | GPIO 23 | 3.3 V logic input at sensor is usually tolerant |
| HC-SR04 ECHO | GPIO 19 | Use voltage divider: 1 kOhm series + 2 kOhm to ground |
| MPU6050 SDA | GPIO 21 | Add 3.3 V pull-up if absent |
| MPU6050 SCL | GPIO 22 | Add 3.3 V pull-up if absent |
| LDR output | GPIO 34 | ADC input only |
| Buzzer | GPIO 25 | Transistor driver for 5 V buzzer |
| Red LED | GPIO 26 | Series resistor |
| Green LED | GPIO 27 | Series resistor |

## Wiring safety

- Do not share grounds incorrectly or connect USB 5 V and external supply to the ESP32 3.3 V rail.
- Use a transistor or MOSFET for buzzer and LED current.
- Keep ESP32, sensor grounds, and power supply grounds common.
- Add a fuse or current limit for external power.

## Firmware

The MicroPython firmware is in [esp32_firmware/main.py](esp32_firmware/main.py). In Thonny, open `roadguard_config.example.py`, save a device copy as `roadguard_config.py`, and update the Wi-Fi credentials and laptop's LAN IPv4 address before copying both files to the ESP32. Do not use `localhost` or `127.0.0.1` for the server URL: those addresses refer to the ESP32 itself. The device-specific `roadguard_config.py` is excluded from source control.

Start FastAPI on the laptop with `$env:ROADGUARD_API_HOST="0.0.0.0"; python -m backend.main` so another device on the trusted LAN can connect. Permit port 8001 through the laptop firewall only on a trusted private network; do not expose the development API to the public internet. The firmware synchronizes its clock with NTP before sending because the API rejects timestamps more than 10 seconds from server time. Its Unix-second sequence number remains increasing across normal device restarts; if the system clock is corrected backwards, the API rejects the older sequence until the clock advances beyond the last accepted reading.

The firmware reads MPU6050 identity, calibrates startup offsets, publishes calibrated acceleration/gyro values, and marks sensor validity explicitly. Physical MPU6050 samples, NTP availability, and network behavior still require operator verification. The buzzer and indicator pins initialize inactive; no output is automatically activated by the simulation.
