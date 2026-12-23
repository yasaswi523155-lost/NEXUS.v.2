# API Documentation

FastAPI interactive documentation: `http://127.0.0.1:8001/docs`

## Sensor ingestion

`POST /api/sensors/readings`

Required fields:

- `device_id`
- `timestamp`
- `sequence_number`
- `firmware_version`
- `sensor_validity`

Optional sensor objects are `ultrasonic`, `acceleration`, `gyroscope`, and `ldr_raw`.

## Status endpoints

- `GET /health`
- `GET /api/dashboard/overview`
- `GET /api/monitoring/status`
- `GET /api/driver/status`
- `GET /api/sensors`
- `GET /api/risk`
- `GET /api/ai-modules`
- `GET /api/people-animals`
- `GET /api/weather?city={city}` (user-entered city; current public weather from Open-Meteo)
- `GET /api/analytics?period=24h|7d|30d`
- `GET /api/demo/state`
- `GET /api/demo/history`
- `POST /api/demo/start`
- `POST /api/demo/pause`
- `POST /api/demo/resume`
- `POST /api/demo/reset`
- `POST /api/demo/alerts/{alert_id}/acknowledge`
- `POST /api/demo/alerts/{alert_id}/resolve`
- `GET /api/devices`
- `GET /api/risk/latest`
- `GET /api/modules`
- `GET /api/alerts`
- `POST /api/alerts/{alert_id}/acknowledge`
- `GET /api/analytics`
- `GET /api/logs`
- `GET /api/logs.csv`
- `GET /api/configuration`
- `PUT /api/configuration`
- `POST /api/auth/operators`
- `POST /api/auth/login`
- `WS /ws/status`

Messages older than 10 seconds or outside configured sensor ranges are rejected.

Demo endpoints return synthetic values and are independent of ESP32 telemetry. The generated dashboard history and demo alerts remain in memory for the current backend process; they are not production records.
