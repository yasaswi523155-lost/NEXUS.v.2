def estimate_risk(sensor: dict, drowsiness: dict | None = None) -> dict:
    if sensor.get("source") != "SIMULATED_SENSOR":
        return {
            "category": "UNKNOWN",
            "reasons": ["No simulated sensor reading is available."],
            "experimental": True,
        }
    score = 0
    reasons = []
    distance = float(sensor.get("ultrasonic_cm", 400))
    ldr = int(sensor.get("ldr_raw", 4095))
    accel_x = float(sensor.get("accel_x", 0))
    gyro_max = max(
        abs(float(sensor.get("gyro_x", 0))),
        abs(float(sensor.get("gyro_y", 0))),
        abs(float(sensor.get("gyro_z", 0))),
    )
    if distance <= 40:
        score += 4
        reasons.append("Ultrasonic distance is in the critical range.")
    elif distance <= 80:
        score += 2
        reasons.append("Ultrasonic distance is in the caution/warning range.")
    if accel_x <= -1.2:
        score += 3
        reasons.append("Abrupt braking-like acceleration is detected.")
    if gyro_max >= 40:
        score += 2
        reasons.append("Abnormal angular vibration is detected.")
    if ldr < 800:
        score += 1
        reasons.append("The simulated LDR reading indicates dark conditions.")
    if drowsiness and drowsiness.get("status") == "DROWSY":
        score += 3
        reasons.append("The actual webcam drowsiness state is DROWSY.")
    if not reasons:
        reasons.append("No configured risk threshold is crossed.")
    category = "LOW" if score < 3 else "MEDIUM" if score < 7 else "HIGH"
    return {"category": category, "score": score, "reasons": reasons, "experimental": True}
