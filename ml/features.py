"""Single source of truth for the model's input columns.
If you switch to a real dataset, map its columns to these names in train.py."""
CATEGORICAL = {
    "weather":      ["Fine", "Rain", "Snow", "Fog", "High winds"],
    "road_type":    ["Single carriageway", "Dual carriageway", "Roundabout", "Slip road", "One way street"],
    "light":        ["Daylight", "Darkness - lit", "Darkness - unlit"],
    "vehicle_type": ["Car", "Motorcycle", "Bicycle", "Van", "Bus", "Heavy goods vehicle"],
    "area_type":    ["Urban", "Rural"],
}
NUMERIC = ["speed_limit", "hour"]
SPEED_LIMITS = [20, 30, 40, 50, 60, 70]
FEATURES = list(CATEGORICAL) + NUMERIC
TARGET = "severe"      # 1 = Serious/Fatal accident, 0 = Slight accident
LABELS = {
    "weather": "Weather", "road_type": "Road type", "light": "Light condition",
    "vehicle_type": "Vehicle type", "area_type": "Area type",
    "speed_limit": "Speed limit", "hour": "Hour of day",
}
