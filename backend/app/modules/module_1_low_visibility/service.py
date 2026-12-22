def assess_low_visibility(sensor: dict) -> dict:
    source = sensor.get("source")
    ldr = sensor.get("ldr_raw")
    if source != "SIMULATED_SENSOR" or not isinstance(ldr, int):
        return {
            "status": "UNKNOWN",
            "light_intensity": None,
            "light_class": "UNKNOWN",
            "visibility_status": "UNKNOWN",
            "timestamp": None,
            "fog_claim": False,
        }
    return {
        "status": "ACTIVE",
        "light_intensity": ldr,
        "light_class": sensor.get("ldr_class"),
        "visibility_status": "LOW_VISIBILITY" if ldr < 800 else "NORMAL",
        "timestamp": sensor.get("timestamp"),
        "fog_claim": False,
    }
