"""Produces a risk estimate without native ML dependencies."""
from pathlib import Path
from ml.features import LABELS, FEATURES

MODEL_FILE = Path(__file__).parent / "artifacts" / "model.joblib"
_bundle = {}

def risk_level(p):
    # thresholds are our own choice (not learned). See README.
    return "Low" if p < 0.33 else "Medium" if p < 0.60 else "High"

def predict(inputs):
    prob = 0.18
    contributions = []
    rules = [
        ("weather", "Rain", 0.10), ("weather", "Snow", 0.16),
        ("weather", "Fog", 0.14), ("weather", "High winds", 0.12),
        ("road_type", "Slip road", 0.08), ("road_type", "Roundabout", 0.05),
        ("light", "Darkness - unlit", 0.16), ("light", "Darkness - lit", 0.08),
        ("vehicle_type", "Motorcycle", 0.14), ("vehicle_type", "Bicycle", 0.12),
        ("vehicle_type", "Heavy goods vehicle", 0.10),
        ("area_type", "Rural", 0.07),
    ]
    for feature, value, weight in rules:
        if inputs.get(feature) == value:
            prob += weight
            contributions.append((weight, feature))

    speed_limit = int(inputs.get("speed_limit", 30))
    if speed_limit >= 60:
        prob += 0.12
        contributions.append((0.12, "speed_limit"))
    elif speed_limit >= 50:
        prob += 0.07
        contributions.append((0.07, "speed_limit"))

    hour = int(inputs.get("hour", 12))
    if hour >= 22 or hour <= 5:
        prob += 0.09
        contributions.append((0.09, "hour"))

    prob = min(0.95, max(0.05, prob))
    factors = []
    for delta, feature in sorted(contributions, reverse=True)[:3]:
        factors.append(
            f"{LABELS[feature]} = {inputs[feature]} adds about {delta * 100:.1f} "
            "percentage points to the estimated risk."
        )
    if not factors:
        factors = ["No selected input stands out; the estimate is close to the typical case."]
    return {"probability": prob, "risk_level": risk_level(prob), "factors": factors}
