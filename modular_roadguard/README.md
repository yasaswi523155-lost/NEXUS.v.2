# Modular NEXUS Prototype

The modular package is hardware-optional and disconnected by default.

Run:

```powershell
python -m modular_roadguard.main
```

Environment examples:

```text
ROADGUARD_SERIAL_PORT=COM7
ROADGUARD_ENABLE_GPIO=false
ROADGUARD_ENABLE_SIMULATION=false
ROADGUARD_MODEL_DIR=models
ROADGUARD_LOG_DIR=logs
```

Install only required camera dependencies:

```powershell
python -m pip install opencv-python
python -m pip install mediapipe joblib scikit-learn
```

No raw frames or personal identity are persisted. M2, M3, and M4 remain NOT CONFIGURED unless a camera/model/validated model is available.

## Hardware interfaces

- MPU6050: I2C on ESP32 GPIO 21/22 with automatic raw-to-g calibration and startup offset calibration.
- NEO-6M: connect through Pi UART/USB and set `ROADGUARD_GPS_SERIAL_PORT`.
- MQTT: set `ROADGUARD_MQTT_BROKER` to publish anonymous telemetry events.
- GPIO/LCD/buzzer: set `ROADGUARD_ENABLE_GPIO=true` only after Pi hardware is physically wired and the RPi.GPIO and RPLCD packages are available.
- ESP32 outputs remain fail-safe: green is default, red/amber/buzzer are only set from validated application control.
