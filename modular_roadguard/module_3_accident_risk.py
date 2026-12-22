from __future__ import annotations

import os
from collections import deque
from typing import Optional

try:
    from .config_and_bus import EventBus, HardwareConfig
except ImportError:
    from config_and_bus import EventBus, HardwareConfig


class AccidentRiskEngine:
    def __init__(self, bus: EventBus, config: HardwareConfig) -> None:
        self.bus = bus
        self.config = config
        self._model = None
        self._features = None
        model_path = os.path.join(config.model_directory, "accident_risk.joblib")
        if os.path.isfile(model_path):
            try:
                import joblib
                bundle = joblib.load(model_path)
                self._model = bundle["model"] if isinstance(bundle, dict) and "model" in bundle else bundle
                self._features = bundle.get("features") if isinstance(bundle, dict) else None
                bus.publish("module_status", {
                    "module": "M3", "status": "MODEL LOADED"
                }, "module_3")
            except Exception as exc:
                bus.publish("module_status", {
                    "module": "M3", "status": "ERROR", "detail": str(exc)
                }, "module_3")
        else:
            bus.publish("module_status", {
                "module": "M3", "status": "NOT TRAINED",
                "detail": "No documented accident-risk model loaded"
            }, "module_3")

    def assess(self, sensor: dict, drowsiness: dict | None = None,
               detection: dict | None = None) -> dict:
        reasons = []
        score = 0
        distance = sensor.get("ultrasonic_cm")
        if isinstance(distance, (int, float)):
            if distance <= self.config.ultrasonic_stop_cm:
                score += 40
                reasons.append("Obstacle is within the stop threshold.")
            elif distance <= self.config.ultrasonic_warning_cm:
                score += 20
                reasons.append("Obstacle is within the warning threshold.")
        if sensor.get("visibility_status") == "LOW_LIGHT":
            score += 15
            reasons.append("Low ambient light was detected.")
        if drowsiness and drowsiness.get("state") in {"EARLY_FATIGUE", "CRITICAL_DROWSINESS"}:
            score += 35 if drowsiness["state"] == "CRITICAL_DROWSINESS" else 20
            reasons.append("Driver drowsiness state requires attention.")
        if detection and detection.get("detections"):
            score += 10
            reasons.append("The verified vehicle model returned detections.")
        if not reasons:
            reasons.append("No configured threshold was crossed.")
        level = "LOW" if score < 25 else "MEDIUM" if score < 60 else "HIGH"
        return {
            "category": level,
            "evidence_score": min(score, 100),
            "probability_claim": False,
            "reasons": reasons,
        }


def train_accident_risk_model(csv_path: str, model_path: str,
                              target_column: str = "accident") -> dict:
    import joblib
    import pandas as pd
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.ensemble import HistGradientBoostingClassifier

    frame = pd.read_csv(csv_path)
    if target_column not in frame.columns:
        raise ValueError(f"Missing target column: {target_column}")
    features = [column for column in frame.columns if column != target_column]
    numeric = frame[features].select_dtypes(include="number").columns.tolist()
    categorical = [column for column in features if column not in numeric]
    transformers = []
    if numeric:
        transformers.append(("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric))
    if categorical:
        transformers.append(("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical))
    model = Pipeline([
        ("features", ColumnTransformer(transformers)),
        ("classifier", HistGradientBoostingClassifier(max_iter=200)),
    ])
    model.fit(frame[features], frame[target_column])
    os.makedirs(os.path.dirname(model_path) or ".", exist_ok=True)
    joblib.dump({"model": model, "features": features}, model_path)
    return {"status": "TRAINED", "feature_count": len(features), "model_path": model_path}
