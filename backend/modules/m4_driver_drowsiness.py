def module_status() -> dict:
    return {
        "status": "NOT CONFIGURED",
        "reason": "No camera or eye-landmark model is configured.",
        "driver_state": "UNKNOWN",
        "detections": [],
    }
