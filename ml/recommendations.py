"""Rule-based prevention engine (no learning: plain if/then rules)."""

def recommend(inputs, risk_level):
    tips = []
    light, weather = inputs["light"], inputs["weather"]
    speed, hour, veh = int(inputs["speed_limit"]), int(inputs["hour"]), inputs["vehicle_type"]
    if light == "Darkness - unlit":
        tips.append("Unlit roads: use dipped/full beams correctly, slow down, and expect pedestrians, cyclists or animals.")
    elif light == "Darkness - lit":
        tips.append("In the dark, even on lit roads, keep a longer following distance and watch for hidden road users.")
    if weather in ("Rain", "Snow", "Fog"):
        tips.append(f"{weather}: reduce speed well below the limit and at least double your following distance.")
    if weather == "Fog":
        tips.append("In fog use dipped headlights and fog lights only when visibility is very poor.")
    if weather == "High winds":
        tips.append("High winds: grip the wheel firmly and leave extra room when passing cyclists, motorcycles and lorries.")
    if speed >= 60:
        tips.append("High speed limit: crash forces rise sharply with speed, so never exceed the limit and keep your distance.")
    if hour in (22, 23, 0, 1, 2, 3, 4, 5):
        tips.append("Late-night/early-morning driving: fatigue is a major risk. Take a break if you feel sleepy.")
    if veh == "Motorcycle":
        tips.append("Motorcyclists: wear a certified helmet and protective gear and keep out of drivers' blind spots.")
    if veh == "Bicycle":
        tips.append("Cyclists: use lights and reflective clothing, and wear a helmet.")
    if veh == "Heavy goods vehicle":
        tips.append("Heavy vehicles need much longer stopping distances; plan braking early.")
    if inputs["area_type"] == "Urban":
        tips.append("Urban area: watch for pedestrians at crossings and junctions.")
    if risk_level == "High":
        tips.insert(0, "Overall risk is HIGH for these conditions: consider delaying the journey, choosing another route, or driving much more cautiously.")
    elif risk_level == "Medium":
        tips.insert(0, "Overall risk is MEDIUM: stay alert and apply the advice below.")
    else:
        tips.insert(0, "Overall risk is LOW for these conditions, but stay alert; conditions can change quickly.")
    return tips
