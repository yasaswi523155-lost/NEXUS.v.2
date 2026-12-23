# NEXUS Project Module Map

## Module ownership

| Area | Dedicated file | Responsibility |
|---|---|---|
| Shared configuration and event bus | `config_and_bus.py` | Pins, intervals, thresholds, environment settings, thread-safe bus |
| Module 1 | `module_1_gantry_sensing.py` | ESP32/HTTP/serial ingestion, LDR/ultrasonic normalization |
| Module 2 | `module_2_track_and_vehicle.py` | Track sensors, traffic outputs, optional SVM vehicle inference |
| Module 3 | `module_3_accident_risk.py` | Historical model loading/training and explainable risk assessment |
| Module 4 | `module_4_drowsiness_monitoring.py` | Webcam, EAR, MAR, PERCLOS, head pose, gaze, drowsiness hysteresis |
| Module 5 | `module_5_privacy_telemetry.py` | Anonymous event logs, dashboard delivery, LCD summary |
| System orchestration | `main.py` | Module lifecycle and cross-module bridge |

## Existing project files

Keep the existing applications outside this modular edge package:

- `roadguard/` — Flask dashboard
- `config/`, `predictor/`, `ml/`, `templates/` — existing Django prototype
- `backend/` — FastAPI integration and existing API adapters
- `esp32_firmware/main.py` — ESP32 sensor publisher
- `instance/`, `logs/` — runtime SQLite and anonymized logs

Within `backend/modules/`, these files are compatibility adapters:

- `m1_low_visibility.py` → Module 1
- `m2_night_vehicle.py` → Module 2
- `m3_accident_risk.py` → Module 3
- `m4_driver_drowsiness.py` → Module 4
- `m5_privacy.py` → Module 5
- `m6_people_animals.py` → optional extras outside the five-module edge runner

The modular files under `modular_roadguard/` are the dedicated implementation for the Raspberry Pi 5 edge system. Backend routes and the Flask UI are thin presentation/integration layers and must not contain module-specific inference logic.
