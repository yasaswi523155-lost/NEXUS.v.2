import sqlite3
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, url_for, request, Response, send_file
from urllib.request import Request as UrlRequest

main = Blueprint("main", __name__)

NAV_ITEMS = [
    ("CONTROL ROOM", "Dashboard", "main.dashboard", None, "dashboard"),
    ("MONITORING", "Gantry sensing", "main.section", "gantry-sensing", "gantry"),
    ("MONITORING", "Vehicle tracking", "main.section", "vehicle-tracking", "vehicle"),
    ("MONITORING", "Driver monitoring", "main.section", "driver-monitoring", "driver"),
    ("INCIDENTS", "Accident detection", "main.section", "accident-detection", "incident"),
    ("INCIDENTS", "Accident hotspots", "main.section", "hotspot-map", "risk"),
    ("INCIDENTS", "Risk analysis", "main.section", "risk-prediction", "risk"),
    ("INCIDENTS", "Weather monitoring", "main.section", "weather-monitoring", "weather"),
    ("SYSTEM", "Privacy & telemetry", "main.section", "privacy-telemetry", "privacy"),
    ("SYSTEM", "Emergency alerts", "main.section", "alerts", "alerts"),
    ("SYSTEM", "Analytics", "main.section", "analytics", "analytics"),
    ("SYSTEM", "System settings", "main.section", "system-settings", "settings"),
]

MODULES = [
    ("M1", "Low-visibility assessment", "RULE-BASED READY"),
    ("M2", "Night-time vehicle detection", "MODEL NOT CONFIGURED"),
    ("M3", "Accident risk estimation", "EXPERIMENTAL RULES"),
    ("M4", "Driver drowsiness monitoring", "LOCAL · OPT-IN"),
    ("M5", "Privacy-preserving processing", "ACTIVE"),
    ("M6", "People and animal detection", "NOT CONFIGURED"),
]

PAGES = {
    "live-monitoring": {
        "title": "Live road monitoring",
        "eyebrow": "ROAD CAMERA",
        "description": "A future local camera view will only be shown after privacy processing succeeds.",
        "notice": "Camera NOT CONNECTED. No image is being captured, transmitted, or stored.",
        "cards": [
            ("Road camera", "NOT CONNECTED", "No frames available."),
            ("Privacy filter", "NOT ACTIVE", "No preview is available without a verified privacy filter."),
            ("Vehicle detections", "NOT MEASURED", "Object detection is not running."),
            ("Danger zone", "NOT CONFIGURED", "No road-zone overlay has been set up."),
        ],
        "detail_heading": "Monitoring status",
        "details": [
            "Video preview is withheld while camera and privacy processing are unavailable.",
            "No vehicle, stopped-vehicle, pedestrian, or animal detections are claimed.",
        ],
    },
    "ai-modules": {
        "title": "AI modules",
        "eyebrow": "PROCESSING STATUS",
        "description": "Six coordinated modules expose explicit status, provenance, and availability across the local system.",
        "notice": "Rule-based outputs, opt-in local processing, unavailable detectors, and trained-model status are distinguished.",
        "cards": [(code, name, status) for code, name, status in MODULES],
        "detail_heading": "Model integrity",
        "details": [
            "Training, evaluation, and inference will be reported only after execution on documented data.",
            "Rule-based development behavior will be labelled separately from trained-model output.",
        ],
    },
    "sensors": {
        "title": "Sensor monitoring",
        "eyebrow": "ESP32 CONNECTION",
        "description": "Live sensor values will appear here only after validated ESP32 messages are received.",
        "notice": "ESP32 NOT CONNECTED. All sensor values are NOT MEASURED.",
        "cards": [
            ("Fog / visibility sensor", "NOT CONNECTED", "No calibrated visibility measurement."),
            ("Ultrasonic sensor 1", "NOT CONNECTED", "Distance NOT MEASURED."),
            ("Ultrasonic sensor 2", "NOT CONNECTED", "Distance NOT MEASURED."),
            ("GPS", "NOT CONNECTED", "Location and speed NOT MEASURED."),
        ],
        "detail_heading": "Input status",
        "details": [
            "No sensor values are simulated or presented as real readings.",
            "Incoming values will require shape, range, units, timestamp, and freshness validation.",
        ],
    },
    "risk": {
        "title": "Accident risk estimate",
        "eyebrow": "RISK ENGINE",
        "description": "The intended estimate combines road conditions and validated module outputs; it is not a prediction guarantee.",
        "notice": "MODEL MISSING. Current risk is UNKNOWN; no probability or risk category is being estimated.",
        "cards": [
            ("Risk category", "UNKNOWN", "No current estimate."),
            ("Model", "NOT TRAINED", "No verified trained model is available."),
            ("Input features", "NOT MEASURED", "No live sensor or detection features."),
        ],
        "detail_heading": "Interpretation",
        "details": [
            "A future risk estimate will describe conditions, not guarantee that an accident will occur.",
            "Model probability will be distinguished from calibrated probability.",
        ],
    },
    "driver-monitoring": {
        "title": "Driver monitoring",
        "eyebrow": "DRIVER CAMERA",
        "description": "Local, opt-in driver monitoring. Camera access starts only after an operator requests it.",
        "notice": "Camera status and driver state come from the local API; no face recognition or identity tracking is used.",
        "cards": [
            ("Camera", "NOT STARTED", "Camera stays off until explicitly started."),
            ("Driver state", "UNKNOWN", "No eye or head movement measurement."),
            ("Drowsiness model", "EXPERIMENTAL", "Available processing is not a validated or trained NEXUS model."),
        ],
        "detail_heading": "Privacy",
        "details": [
            "Camera frames are processed locally only after an explicit start; the preview is privacy-filtered.",
            "Facial recognition and individual identity tracking are out of scope.",
        ],
    },
    "people-animals": {
        "title": "People and animal detection",
        "eyebrow": "ROAD HAZARDS",
        "description": "The planned detector identifies object categories and road-zone hazards, never personal identities.",
        "notice": "Camera and object detector NOT CONNECTED. Hazard state is UNKNOWN.",
        "cards": [
            ("Object detector", "NOT IMPLEMENTED", "No people or animal detections."),
            ("Danger zone", "NOT CONFIGURED", "No zone geometry is active."),
            ("Amber warning", "DISABLED", "Hardware output is disabled."),
        ],
        "detail_heading": "Detection status",
        "details": [
            "No people, animal, or vehicle counts are available.",
            "Object-category detection will not identify individuals.",
        ],
    },
    "alerts": {
        "title": "Emergency alert center",
        "eyebrow": "ALERT OPERATIONS",
        "description": "Review recorded API alerts separately from alerts generated by the shared demonstration simulation.",
        "notice": "Browser and API alerts are informational. Physical alert outputs are not connected or enabled.",
        "cards": [
            ("Recorded alerts", "LOCAL API", "Read from the local alert database when available."),
            ("Demo alerts", "SIMULATION ONLY", "Generated only while the demonstration state is active."),
            ("Physical outputs", "DISABLED", "LEDs, buzzer, and LCD are not connected."),
        ],
        "detail_heading": "Alert history",
        "details": ["Recorded API alerts and shared demo alerts are shown as separate sources."],
    },
    "gantry-sensing": {
        "title": "Gantry sensing",
        "eyebrow": "ROAD-SIDE TELEMETRY",
        "description": "Inspect validated ESP32 readings and the clearly separated laptop simulation stream.",
        "notice": "No sensor reading is treated as current unless its source, validity, and timestamp are available.",
        "cards": [
            ("ESP32 connection", "NOT CONNECTED", "Device state is checked through the local API."),
            ("Ultrasonic distance", "NOT MEASURED", "Shown only for valid, fresh readings."),
            ("Visibility sensor", "NOT MEASURED", "LDR is a raw light reading, not a calibrated visibility distance."),
            ("GPS coordinates", "NOT PROVIDED", "The current sensor message schema does not include GPS."),
        ],
        "detail_heading": "Sensor provenance",
        "details": [
            "Simulation readings are labelled SIMULATED and are never presented as hardware measurements.",
            "The API validates sensor shape, ranges, sequence numbers, and timestamp freshness before accepting readings.",
        ],
    },
    "vehicle-tracking": {
        "title": "Vehicle tracking",
        "eyebrow": "VEHICLE TELEMETRY",
        "description": "Vehicle detections and locations appear only when a configured detector and verified location source provide them.",
        "notice": "No configured vehicle-detection model or GPS coordinates are currently available.",
        "cards": [
            ("Vehicle detector", "NOT CONFIGURED", "No detection model is connected."),
            ("Vehicles in view", "NO DATA", "No live vehicle count is available."),
            ("GPS location", "NOT PROVIDED", "No vehicle coordinates are available."),
            ("Speed", "NOT MEASURED", "Simulation speed is shown separately as simulated."),
        ],
        "detail_heading": "Tracking provenance",
        "details": [
            "The local demo may generate a speed value, but it does not represent a tracked vehicle.",
            "No route, marker, vehicle identity, or GPS coordinate is fabricated for this page.",
        ],
    },
    "accident-detection": {
        "title": "Accident detection",
        "eyebrow": "INCIDENT MONITORING",
        "description": "Crash confirmation separates suspected impacts, cancelled false alerts and confirmed accidents.",
        "notice": "Confirmation requires multiple sensor conditions. Countdown and emergency dispatch remain separated; physical hardware is not claimed.",
        "cards": [
            ("Confirmation state", "NORMAL", "No suspected impact."),
            ("MPU6050 / SW-420", "NOT CONNECTED", "Optional impact and vibration readings."),
            ("Cancellation countdown", "10 seconds", "Configurable when a hardware sensor is connected."),
            ("Emergency delivery", "NOT CONFIGURED", "Only confirmed incidents can trigger notification workflows."),
        ],
        "detail_heading": "Incident evidence",
        "details": [
            "The experimental risk module estimates configured conditions; it does not confirm that an accident occurred.",
            "No emergency contact, dispatch service, or hardware alarm is enabled.",
        ],
    },
    "hotspot-map": {
        "title": "Accident hotspot map",
        "eyebrow": "E2 · LOCATION INTELLIGENCE",
        "description": "Historical clusters are displayed with severity and accident frequency.",
        "notice": "Hotspots are empty until built from an explicit dataset. The existing demo CSV is fictional demonstration data.",
        "cards": [
            ("Total hotspots", "NO DATA", "Build from a historical or demonstration dataset."),
            ("Highest-risk cluster", "NO DATA", "Not inferred until records are available."),
            ("Map", "NOT CONFIGURED", "No external geospatial map is loaded."),
            ("Source", "DATASET PENDING", "Use real validated accident records for operational use."),
        ],
        "detail_heading": "Hotspot provenance",
        "details": [
            "Demonstration hotspots must remain clearly labelled and are not real accident locations.",
            "Severity and frequency define cluster importance.",
        ],
    },
    "weather-monitoring": {
        "title": "Weather monitoring",
        "eyebrow": "E6 · ENVIRONMENTAL INPUT",
        "description": "Display weather API or vehicle sensor context used by accident risk analysis.",
        "notice": "Weather is environmental context only. Humidity alone does not prove fog or rainfall.",
        "cards": [
            ("Temperature", "NOT REQUESTED", "Public weather or DHT11 sensor."),
            ("Humidity", "NOT REQUESTED", "Not an isolated accident indicator."),
            ("Rain", "NOT AVAILABLE", "Requires an available rain sensor or precipitation feed."),
            ("Risk integration", "NOT TRAINED", "E6 is only integrated with a verified model when available."),
        ],
        "detail_heading": "Weather status",
        "details": [
            "GPS-based public weather is requested explicitly and stored locally.",
            "Sensor and public weather sources are labelled separately.",
        ],
    },
    "risk-prediction": {
        "title": "Accident risk analysis",
        "eyebrow": "RISK INTELLIGENCE",
        "description": "Review rule-based estimates with their input provenance. No trained NEXUS prediction model is available.",
        "notice": "A risk category is not a probability or a guarantee. Missing or stale input means UNKNOWN, not LOW risk.",
        "cards": [
            ("Latest recorded risk", "UNKNOWN", "Validated API assessment, if available."),
            ("Experimental estimate", "UNKNOWN", "Development-only rule-based output."),
            ("Trained model", "NOT TRAINED", "No verified model result is available."),
            ("Recommendations", "ADVISORY", "General road-safety guidance only."),
        ],
        "detail_heading": "Risk interpretation",
        "details": [
            "Recorded API assessments and simulation estimates are displayed separately.",
            "Risk scoring does not confirm an accident or replace road authority guidance.",
        ],
    },
    "privacy-telemetry": {
        "title": "Privacy & telemetry",
        "eyebrow": "LOCAL DATA GOVERNANCE",
        "description": "Inspect privacy safeguards and telemetry availability for the local monitoring system.",
        "notice": "Camera processing is local and opt-in. Raw camera frames are not retained by the application.",
        "cards": [
            ("Image retention", "DISABLED", "Raw images are not stored by the privacy service."),
            ("Identity tracking", "DISABLED", "Facial identity recognition is out of scope."),
            ("Telemetry", "LOCAL API", "Only validated readings and anonymous event metadata are handled."),
            ("Device transmission", "NOT CONNECTED", "No device is currently reporting."),
        ],
        "detail_heading": "Privacy controls",
        "details": [
            "Driver camera preview is withheld unless the local privacy filter succeeds.",
            "Metadata retention settings and local module status are available from the API when it is running.",
        ],
    },
    "system-settings": {
        "title": "System settings",
        "eyebrow": "LOCAL CONFIGURATION",
        "description": "Review runtime and service readiness. Hardware outputs remain disabled unless configured for real hardware.",
        "notice": "This page is read-only; use documented environment variables and deployment configuration for changes.",
        "cards": [
            ("Dashboard", "LOCALHOST", "Flask interface bound to the local machine by default."),
            ("API", "LOCAL SERVICE", "FastAPI service provides module and telemetry endpoints."),
            ("Simulation", "OPT-IN", "Demo generation requires an explicit start action."),
            ("Hardware outputs", "DISABLED", "Simulation does not activate physical outputs."),
        ],
        "detail_heading": "Runtime configuration",
        "details": [
            "The local API health endpoint reports service and database readiness.",
            "Secrets belong in environment variables; never expose local credentials in the dashboard.",
        ],
    },
    "analytics": {
        "title": "Analytics and reports",
        "eyebrow": "HISTORICAL DATA",
        "description": "Compare recorded sensor/API history with clearly labelled demo trends. Public weather is fetched only for a city you enter.",
        "notice": "Recorded telemetry, synthetic simulation, and public weather are shown separately; none is an accident prediction.",
        "cards": [
            ("Incident totals", "NO DATA", "No event records."),
            ("Risk distribution", "NO DATA", "No risk estimates."),
            ("Sensor history", "NO DATA", "No sensor readings."),
            ("CSV export", "NOT AVAILABLE", "Export requires stored records."),
        ],
        "detail_heading": "Reporting",
        "details": [
            "Recorded readings are from the validated API database and are not independently verified as physical hardware.",
            "Demo history is generated from one shared simulation state. Weather is sourced live from Open-Meteo after a city search.",
        ],
    },
    "logs": {
        "title": "Historical logs",
        "eyebrow": "EVENT RECORDS",
        "description": "Anonymous event metadata will be searchable after persistence is implemented.",
        "notice": "NO RECORDS. Events are not yet being collected or stored.",
        "cards": [
            ("Stored events", "NO DATA", "No event history."),
            ("Module filter", "NOT AVAILABLE", "No module events to filter."),
            ("Date filter", "NOT AVAILABLE", "No timestamps are stored."),
        ],
        "detail_heading": "Privacy",
        "details": ["The intended default is anonymous event metadata rather than camera images."],
    },
    "login": {
        "title": "Sign in",
        "eyebrow": "AUTHENTICATION",
        "description": "Operator authentication and protected pages are planned for the backend phase.",
        "notice": "AUTHENTICATION NOT IMPLEMENTED. This page does not accept or store credentials.",
        "cards": [
            ("Account sign-in", "NOT AVAILABLE", "Authentication is planned for Phase 3."),
            ("Account registration", "NOT AVAILABLE", "No accounts can be created."),
        ],
        "detail_heading": "Account safety",
        "details": ["No password fields or credential storage are active in this frontend phase."],
    },
}


@main.app_context_processor
def inject_navigation():
    navigation = []
    for group, label, endpoint, slug, icon in NAV_ITEMS:
        href = url_for(endpoint, **({"slug": slug} if slug else {}))
        navigation.append({"group": group, "label": label, "href": href, "icon": icon})
    return {"navigation": navigation}


@main.get("/")
def landing():
    return redirect(url_for("main.dashboard"))


@main.get("/dashboard")
def dashboard():
    dashboard_file = Path(__file__).resolve().parents[1] / "nexus_dashboard.html"
    return Response(dashboard_file.read_text(encoding="utf-8"), mimetype="text/html")


@main.get("/nexus-dashboard")
def nexus_dashboard():
    dashboard_file = Path(__file__).resolve().parents[1] / "nexus_dashboard.html"
    return Response(dashboard_file.read_text(encoding="utf-8"), mimetype="text/html")


@main.get("/health")
def health():
    connection = sqlite3.connect(current_app.config["DATABASE_PATH"])
    try:
        connection.execute("SELECT 1")
    finally:
        connection.close()
    return jsonify(status="ok", database="connected")


@main.route("/api/backend/<path:api_path>", methods=["GET", "POST", "PUT"])
def backend_proxy(api_path):
    base_url = current_app.config["API_BASE_URL"].rstrip("/")
    query = request.query_string.decode("utf-8")
    url = f"{base_url}/{api_path}" + (f"?{query}" if query else "")
    body = None
    headers = {}
    if request.method in ("POST", "PUT"):
        body = request.get_data()
        if request.is_json:
            headers["Content-Type"] = "application/json"
    try:
        proxy_request = UrlRequest(url, data=body, headers=headers, method=request.method)
        with urlopen(proxy_request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
            status_code = response.status
    except HTTPError as error:
        try:
            return jsonify(json.loads(error.read().decode("utf-8"))), error.code
        except (UnicodeDecodeError, json.JSONDecodeError):
            return jsonify(status="error", detail="FastAPI request failed"), error.code
    except (URLError, TimeoutError):
        return jsonify(status="error", detail="FastAPI backend unavailable"), 503
    return jsonify(payload), status_code


@main.get("/api/roadguard/status")
def roadguard_status():
    base_url = current_app.config["API_BASE_URL"].rstrip("/")
    queries = {
        "health": "/health",
        "modules": "/api/modules",
        "risk": "/api/risk/latest",
        "devices": "/api/devices",
        "alerts": "/api/alerts",
        "analytics": "/api/analytics",
    }
    output = {}
    for name, path in queries.items():
        try:
            with urlopen(f"{base_url}{path}", timeout=2) as response:
                output[name] = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError):
            output[name] = {"status": "unavailable"}
    return jsonify(output)


@main.route("/api/laptop/<path:api_path>", methods=["GET", "POST"])
def laptop_api_proxy(api_path):
    base_url = current_app.config["API_BASE_URL"].rstrip("/")
    url = f"{base_url}/api/{api_path}"
    if request.query_string:
        url = f"{url}?{request.query_string.decode('ascii')}"
    try:
        if request.method == "POST":
            body = request.get_data(cache=True)
            if not body:
                body = json.dumps({}).encode("utf-8")
            upstream = UrlRequest(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        else:
            upstream = UrlRequest(url, method="GET")
        with urlopen(upstream, timeout=8) as response:
            content_type = response.headers.get("Content-Type", "application/json")
            payload = response.read()
            status_code = response.status
    except HTTPError as error:
        content_type = error.headers.get("Content-Type", "application/json")
        payload = error.read()
        status_code = error.code
    except (URLError, TimeoutError):
        return jsonify(status="error", detail="FastAPI backend unavailable"), 503
    if content_type.startswith("image/"):
        return Response(payload, status=status_code, content_type=content_type)
    try:
        return jsonify(json.loads(payload.decode("utf-8"))), status_code
    except (UnicodeDecodeError, json.JSONDecodeError):
        return Response(payload, status=status_code, content_type=content_type)


@main.get("/<slug>")
def section(slug):
    page = PAGES.get(slug)
    if page is None:
        abort(404)
    return render_template("section.html", page=page, slug=slug)
