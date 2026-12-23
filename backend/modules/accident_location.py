import math


PROXIMITY_THRESHOLDS = {
    "critical_m": 100,
    "high_m": 500,
    "medium_m": 1000,
}


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_m = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def proximity_risk(distance_m: float) -> str:
    if distance_m < PROXIMITY_THRESHOLDS["critical_m"]:
        return "CRITICAL"
    if distance_m <= PROXIMITY_THRESHOLDS["high_m"]:
        return "HIGH"
    if distance_m <= PROXIMITY_THRESHOLDS["medium_m"]:
        return "MEDIUM"
    return "LOW"


def combined_risk(distance_m: float, recorded_risk: str) -> str:
    severity = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    proximity = severity.get(proximity_risk(distance_m), 1)
    recorded = severity.get(str(recorded_risk).upper(), 1)
    combined = max(proximity, recorded)
    if combined >= 4:
        return "CRITICAL"
    if combined == 3:
        return "HIGH"
    if combined == 2:
        return "MEDIUM"
    return "LOW"
