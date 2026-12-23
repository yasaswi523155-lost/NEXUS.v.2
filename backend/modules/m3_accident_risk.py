from datetime import datetime, timedelta, timezone
from math import sqrt


def estimate_risk(message: dict, stale_seconds: int = 10) -> dict:
    reasons: list[str] = []
    score = 0

    timestamp = message.get("timestamp")
    if isinstance(timestamp, datetime):
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - timestamp
        if age > timedelta(seconds=stale_seconds):
            return {"category": "UNKNOWN", "reasons": ["Sensor reading is stale."], "score": None}

    validity = message.get("sensor_validity") or {}
    if not validity:
        return {"category": "UNKNOWN", "reasons": ["Sensor validity is missing."], "score": None}

    ultrasonic = message.get("ultrasonic")
    if validity.get("ultrasonic") and ultrasonic:
        distance = float(ultrasonic["distance_cm"])
        if distance < 20:
            score += 4
            reasons.append("Obstacle is within 20 cm.")
        elif distance < 50:
            score += 2
            reasons.append("Obstacle is within 50 cm.")

    acceleration = message.get("acceleration")
    if validity.get("mpu6050_accel") and acceleration:
        magnitude = sqrt(
            float(acceleration["x_g"]) ** 2
            + float(acceleration["y_g"]) ** 2
            + float(acceleration["z_g"]) ** 2
        )
        if magnitude > 2.5:
            score += 3
            reasons.append("Acceleration magnitude exceeds the configured 2.5 g threshold.")

    gyroscope = message.get("gyroscope")
    if validity.get("mpu6050_gyro") and gyroscope:
        magnitude = max(
            abs(float(gyroscope["x_dps"])),
            abs(float(gyroscope["y_dps"])),
            abs(float(gyroscope["z_dps"])),
        )
        if magnitude > 180:
            score += 2
            reasons.append("Angular movement exceeds the configured 180 dps threshold.")

    ldr = message.get("ldr_raw")
    if validity.get("ldr") and isinstance(ldr, int) and ldr < 800:
        score += 1
        reasons.append("Low ambient light is present.")

    if not reasons:
        reasons.append("No configured sensor threshold has been crossed.")

    category = "LOW" if score < 2 else "MEDIUM" if score < 5 else "HIGH"
    return {"category": category, "reasons": reasons, "score": score}
