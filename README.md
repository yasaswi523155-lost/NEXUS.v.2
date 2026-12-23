# NEXUS

Local-first road safety monitoring project, developed in phases for Windows simulation and Raspberry Pi 5 deployment.

## Current status: integrated local DEMO MODE

The Flask dashboard and FastAPI backend provide a shared, clearly labelled demo state for simulated sensors, driver status, risk scoring, road users, alerts, and event history. Driver monitoring uses the local webcam only after an explicit start action; its preview is blurred except for eye regions, and missing/multiple faces fail closed to a fully blurred preview. Validated ESP32 sensor ingestion and local drowsiness processing are available, but physical hardware, model accuracy, and production authentication remain unverified.

The Flask interface uses a responsive operations-console layout with shared navigation for the dashboard, gantry sensing, vehicle tracking, accident detection, risk analysis, driver monitoring, privacy and telemetry, emergency alerts, analytics, and system settings. The existing AI risk assistant, simulation controls, camera privacy handling, and analytics remain available.

The UI distinguishes recorded API telemetry, opt-in local camera processing, experimental estimates, and simulated values. Vehicle detections, accident-event detections, and GPS locations are not currently available; no markers or live values are fabricated. Risk estimates are rule-based or simulated, not trained NEXUS predictions. Physical hardware and outputs remain unverified and disabled.

The dashboard and Vehicle Tracking can request the laptop's browser location after an explicit click and browser permission. Coordinates stay in the page and are not sent to NEXUS or stored; they are separate from vehicle GPS telemetry. The browser or operating system may use its configured location service.

## Run locally on Windows

From the project directory in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m roadguard
```

The separate FastAPI backend is available on port 8001:

```powershell
python -m backend.main
```

Open <http://127.0.0.1:8001/health>. API documentation is available at
<http://127.0.0.1:8001/docs>.

Open <http://127.0.0.1:5000/dashboard>. Start the shared fictional data stream from **Simulation & device controls**; module pages have their own opt-in simulation controls. The Driver Monitoring page asks for an explicit camera start and only serves an eyes-only filtered preview.

The standalone automatic-risk console is at <http://127.0.0.1:5000/nexus-dashboard> (run both Flask and FastAPI). It uses fresh validated ESP32 risk categories and, when explicitly started, local webcam drowsiness status; missing or stale evidence is shown as UNKNOWN. The browser camera is not used for vehicle or incident detection because those models are not configured. The right-hand panel is reserved for the local rule-based assistant. If risk becomes UNKNOWN, the alarm banner, flashing overlay, and buzzer stop, and Mute resets; the risk itself remains UNKNOWN until fresh evidence returns.

To run the tests:

```powershell
python -m pytest backend/tests tests -q
python -m unittest discover -s tests -v
```

The Flask pages include a floating Safety Assistant that polls the local FastAPI safety context. It reports validated API risk, explicitly labelled demo/experimental outputs, webcam drowsiness state, and unavailable or stale inputs; it does not generate trained-model predictions. A high alert is raised for a HIGH/CRITICAL validated risk or demo state with a source timestamp no older than 10 seconds, an active HIGH/CRITICAL alert until acknowledged, or DROWSY from the live (not simulated) webcam. Existing module categories are used; no accident-probability threshold is invented. Browser sound is muted until enabled, and acknowledging an alert silences that unchanged alert. This is a browser-only warning, not a physical hardware output.

Driver monitoring remains opt-in: on the dashboard, click **Webcam Start** to open the chosen local camera and **Webcam Stop** to release it. Face/eye processing is local; the preview leaves only the eye regions visible, and missing or multiple faces produce a fully blurred preview. Weather is requested only after a city is entered on Analytics, and no real traffic-density feed is connected.

Optional local YOLO face detection supplements the existing MediaPipe eye-landmark processing. Install `ultralytics`, set `NEXUS_YOLO_FACE_MODEL` to a local YOLO face-detection weights file, and restart the API. The weights must include a class named `face`. The model runs on CPU only after the camera is explicitly started; no model is downloaded automatically. This detects face regions only and does not recognize or track identities. Without the package or weights, the dashboard reports the detector as unavailable or not configured.

`ROADGUARD_DEBUG` defaults to false. Keep debug mode disabled outside local development and set a unique `ROADGUARD_SECRET_KEY` before deployment. `ROADGUARD_DATABASE_PATH` can be set to change the SQLite file path.

## Project phases

1. **Foundation:** Flask factory, configuration, SQLite setup, base template, health check, and startup tests.
2. **Frontend:** responsive pages, navigation, and local demo controls.
3. **Backend and database:** SQLite, authentication API, and validated sensor endpoints.
4. **Simulation and real time (current):** shared generated state and dashboard updates.
5. **Hardware:** ESP32 firmware, Raspberry Pi integration, wiring, and safe outputs.
6. **AI/ML:** separately testable modules, documented datasets, and explicit model status.
7. **Risk and alerts:** centralized evidence fusion and alert priority.
8. **Analytics:** historical filters and CSV reporting.
9. **Integration:** end-to-end testing on simulation and available hardware.

## Existing Django prototype

The earlier prototype remains available separately with:

```powershell
python manage.py runserver
```

It uses the original Django settings and database, with a NEXUS-branded admin login and operations overview at `/admin/`. The authenticated overview shows available data-management links and honest disconnected/not-trained states. Create an administrator with `python manage.py createsuperuser`; no default credentials are provided. The NEXUS Flask app uses `python -m roadguard` and defaults to port 5000. Avoid running two development servers on the same port.

## Hardware and model limitations

Hardware operation requires the specified Raspberry Pi 5, ESP32, cameras, and sensors; hardware is not required for the current phase. Windows Security on some systems may block native scientific Python extension modules. Model training and inference are not part of this phase and must not be represented as available until the environment, model, and data have been verified.
