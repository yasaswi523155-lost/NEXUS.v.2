# ESP32 Hardware Connections

## Attached Arduino sketch pin map

The `esp32_firmware/Road_Safety.ino` sketch uses this internally consistent map:

| Component | ESP32 pin |
|---|---|
| Ultrasonic 1 TRIG | GPIO 5 |
| Ultrasonic 1 ECHO | GPIO 18 |
| Ultrasonic 2 TRIG | GPIO 19 |
| Ultrasonic 2 ECHO | GPIO 21 |
| LDR ADC output | GPIO 34 |
| I2C LCD SDA | GPIO 23 |
| I2C LCD SCL | GPIO 22 |
| Buzzer control | GPIO 25 |

Do not use this pin map with other sketches unless wiring is changed and rechecked.
It differs from the older repository hardware table. The Arduino sketch and physical setup must use one map only.

## Mandatory hardware safety checks

- Disconnect USB and external power before changing wiring.
- Measure Echo outputs with a meter/oscilloscope or use a documented 5 V-to-3.3 V divider/level shifter.
- Do not connect a common 5 V HC-SR04 Echo output directly to ESP32 GPIO18 or GPIO21.
- Drive a buzzer, coil, or motor from GPIO25 only through an appropriate transistor/MOSFET stage; do not draw coil/buzzer current directly from the GPIO.
- Verify buzzer supply voltage and polarity, transistor base resistor, and flyback/protection where required.
- Use a common ground and do not back-feed USB 5 V and an external supply into ESP32 rails.
- Confirm LCD I2C address (commonly `0x27`, sometimes `0x3F`) and voltage level before powering.
- GPIO34 is input/ADC-only.
- GPIO21/22/23/25/18/19/5 assignments must match the sketch; GPIO21 is also common I2C but this sketch uses it as ultrasonic Echo2.

ESP32 GPIO is 3.3 V logic. Never connect the 5 V HC-SR04 Echo pin directly to GPIO 19.

## Pins

| Component | ESP32 pin | Notes |
|---|---|---|
| HC-SR04 1 TRIG | GPIO 5 | 3.3 V logic input at sensor is usually tolerant |
| HC-SR04 1 ECHO | GPIO 18 | Use voltage divider: 1 kOhm series + 2 kOhm to ground |
| HC-SR04 2 TRIG | GPIO 19 | 3.3 V logic input at sensor is usually tolerant |
| HC-SR04 2 ECHO | GPIO 21 | Use voltage divider: 1 kOhm series + 2 kOhm to ground |
| LDR output | GPIO 34 | ADC input only |
| I2C LCD SDA | GPIO 23 | Verify LCD I2C address and supply |
| I2C LCD SCL | GPIO 22 | 3.3 V pull-up/supply as appropriate |
| Buzzer | GPIO 25 | Transistor driver for 5 V buzzer |

## Wiring safety

- Do not share grounds incorrectly or connect USB 5 V and external supply to the ESP32 3.3 V rail.
- Use a transistor or MOSFET for buzzer and LED current.
- Keep ESP32, sensor grounds, and power supply grounds common.
- Add a fuse or current limit for external power.

## Firmware

The MicroPython firmware is in [esp32_firmware/main.py](esp32_firmware/main.py). In Thonny, open `roadguard_config.example.py`, save a device copy as `roadguard_config.py`, and update the Wi-Fi credentials and laptop's LAN IPv4 address before copying both files to the ESP32. Do not use `localhost` or `127.0.0.1` for the server URL: those addresses refer to the ESP32 itself. The device-specific `roadguard_config.py` is excluded from source control.

Start FastAPI on the laptop with `$env:ROADGUARD_API_HOST="0.0.0.0"; python -m backend.main` so another device on the trusted LAN can connect. Permit port 8001 through the laptop firewall only on a trusted private network; do not expose the development API to the public internet. The firmware synchronizes its clock with NTP before sending because the API rejects timestamps more than 10 seconds from server time. Its Unix-second sequence number remains increasing across normal device restarts; if the system clock is corrected backwards, the API rejects the older sequence until the clock advances beyond the last accepted reading.

The firmware reads MPU6050 identity, calibrates startup offsets, publishes calibrated acceleration/gyro values, and marks sensor validity explicitly. Physical MPU6050 samples, NTP availability, and network behavior still require operator verification. The buzzer and indicator pins initialize inactive; no output is automatically activated by the simulation.
