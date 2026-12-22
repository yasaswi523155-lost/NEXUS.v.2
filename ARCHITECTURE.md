# NEXUS Architecture

The project uses two local development processes:

- Flask serves the existing NEXUS UI on port 5000.
- FastAPI exposes typed backend and hardware APIs on port 8001 in the final Windows command.

The ESP32 is the sensor edge device. Advanced processing runs on the laptop.

## Live data flow

1. ESP32 validates sensors and sends one JSON reading over Wi-Fi or USB serial.
2. FastAPI Pydantic models reject malformed, invalid, or stale messages.
3. SQLite stores validated sensor readings, risk assessments, anonymous events, alerts, and configuration.
4. M1 performs configurable low-light classification. It does not claim fog detection.
5. M3 combines validated ultrasonic, MPU6050, and LDR thresholds into LOW, MEDIUM, HIGH, or UNKNOWN.
6. M5 stores only anonymous metadata and never stores raw camera frames by default.
7. M2, M4, and M6 remain NOT CONFIGURED until cameras and verified models are configured.

## External boundaries

No external sensor or camera is claimed to be connected. Camera processing is disabled unless locally configured. Hardware outputs are disabled by default. Simulation is disabled unless the environment explicitly enables it.
