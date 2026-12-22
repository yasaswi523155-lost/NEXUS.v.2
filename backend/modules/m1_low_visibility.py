def assess_low_visibility(ldr_raw: int | None, ldr_valid: bool) -> dict:
    if not ldr_valid or ldr_raw is None:
        return {
            "status": "UNKNOWN",
            "lighting": "NOT MEASURED",
            "warning": None,
            "reason": "LDR reading is missing or invalid.",
            "fog_claim": False,
        }
    if ldr_raw < 0 or ldr_raw > 4095:
        return {
            "status": "UNKNOWN",
            "lighting": "NOT MEASURED",
            "warning": None,
            "reason": "LDR reading is outside the ESP32 12-bit range.",
            "fog_claim": False,
        }
    if ldr_raw < 800:
        return {
            "status": "LOW_LIGHT",
            "lighting": "NIGHT",
            "warning": "Low ambient light detected.",
            "reason": "Calibrated low-light threshold crossed.",
            "fog_claim": False,
        }
    if ldr_raw < 2200:
        return {
            "status": "DIM",
            "lighting": "DUSK",
            "warning": "Reduced ambient light detected.",
            "reason": "Calibrated dusk threshold crossed.",
            "fog_claim": False,
        }
    return {
        "status": "NORMAL",
        "lighting": "DAY",
        "warning": None,
        "reason": "Ambient light is above the configured dusk threshold.",
        "fog_claim": False,
    }
