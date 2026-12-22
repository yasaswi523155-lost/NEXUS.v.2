# NEXUS Laptop Testing Report

## Executed checks

PASS: 29 FastAPI and modular pytest tests, including shared demo state, API aliases, sensor sequence rejection, ESP32-to-dashboard status, and drowsiness simulation reset.

PASS: 14 Flask, camera, drowsiness, and eyes-only privacy unittest tests.

PASS: Complete Python source compilation.

PASS: Laptop camera index 0 opened and returned a frame.

PASS: FastAPI camera start returned `LIVE_CAMERA`.

PASS: Camera JPEG endpoint returned HTTP 200.

PASS: Sensor simulation returned generated `SIMULATED_SENSOR` values.

PASS: Test alarm endpoint accepted a local tone request.

PASS: Flask dashboard and `/api/laptop/system/status` proxy returned HTTP 200.

PASS: Privacy filter tests confirm clear pixels are limited to eye masks and no/multiple faces produce a fully blurred frame.

## Module status

- M1: PASS for simulated LDR thresholds; no fog claim.
- M2: NOT_CONFIGURED; no verified pretrained vehicle model.
- M3: PASS for transparent simulated rule engine; not a statistically validated predictor.
- M4: PASS for API, camera capture, and face/eye processing integration; live face accuracy requires operator testing.
- M5: PASS for local metadata controls and deletion API.
- M6: NOT_CONFIGURED; no verified pretrained people/animal model.

## Not tested

- Human drowsiness accuracy with a documented and approved test set.
- Laptop alarm audibility across all speakers and Windows audio devices.
- Webcam behavior under different privacy permissions.
- Real ESP32, Raspberry Pi, MPU6050, GPS, and GPIO hardware.
- ESP32 MicroPython runtime, LAN firewall rules, and NTP synchronization on physical hardware.
- Physical webcam eyes-only preview with different lighting, camera angles, and more than one person.
- Actual SVM/vehicle/object model evaluation.
