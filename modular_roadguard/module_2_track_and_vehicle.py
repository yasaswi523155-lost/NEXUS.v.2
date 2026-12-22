from __future__ import annotations

import importlib.util
import os
import threading
from time import sleep

try:
    from .config_and_bus import EventBus, HardwareConfig
except ImportError:
    from config_and_bus import EventBus, HardwareConfig


class TrackAndVehicle:
    def __init__(self, bus: EventBus, config: HardwareConfig) -> None:
        self.bus = bus
        self.config = config
        self._stop = threading.Event()
        self._capture = None
        self._model = None

    def start(self) -> None:
        model_path = os.path.join(self.config.model_directory, "vehicle_svm.joblib")
        if os.path.isfile(model_path):
            try:
                import joblib
                self._model = joblib.load(model_path)
            except Exception as exc:
                self.bus.publish("module_status", {
                    "module": "M2", "status": "ERROR", "detail": str(exc)
                }, "module_2")
        else:
            self.bus.publish("module_status", {
                "module": "M2", "status": "NOT CONFIGURED",
                "detail": "Vehicle SVM model not found"
            }, "module_2")
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)
        if self._capture:
            self._capture.release()

    def control_outputs(self, ultrasonic_cm: float | None) -> dict:
        if ultrasonic_cm is None:
            state = "UNKNOWN"
            amber = False
            red = False
            green = True
        elif ultrasonic_cm <= self.config.ultrasonic_stop_cm:
            state = "STOP"
            amber = True
            red = True
            green = False
        elif ultrasonic_cm <= self.config.ultrasonic_warning_cm:
            state = "WARNING"
            amber = True
            red = False
            green = False
        else:
            state = "CLEAR"
            amber = False
            red = False
            green = True
        return {
            "traffic_state": state,
            "amber": amber,
            "red": red,
            "green": green,
        }

    def detect_vehicle_features(self, frame) -> list[dict]:
        if self._model is None:
            return []
        cv2 = importlib.import_module("cv2")
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        detections = []
        step = max(32, frame.shape[1] // 12)
        for y in range(0, gray.shape[0] - 32, step):
            for x in range(0, gray.shape[1] - 32, step):
                crop = cv2.resize(gray[y:y + 32, x:x + 32], (32, 32))
                features = crop.astype("float32").reshape(1, -1) / 255.0
                prediction = self._model.predict(features)[0]
                if str(prediction).lower() in {"vehicle", "1", "true"}:
                    detections.append({
                        "x": x, "y": y, "width": 32, "height": 32,
                        "class": "vehicle",
                        "source": "verified_svm_model",
                    })
        return detections

    def _run(self) -> None:
        while not self._stop.is_set():
            if importlib.util.find_spec("cv2") is None:
                self.bus.publish("hardware_status", {
                    "module": "M2", "status": "NOT CONFIGURED",
                    "detail": "OpenCV not installed"
                }, "module_2")
                return
            cv2 = importlib.import_module("cv2")
            if self._capture is None:
                self._capture = cv2.VideoCapture(self.config.gantry_camera_index)
                if not self._capture.isOpened():
                    self.bus.publish("hardware_status", {
                        "module": "M2", "status": "DISCONNECTED",
                        "detail": "Gantry camera unavailable"
                    }, "module_2")
                    self._capture.release()
                    self._capture = None
            if self._capture:
                ok, frame = self._capture.read()
                if ok:
                    detections = self.detect_vehicle_features(frame)
                    self.bus.publish("vehicle_detections", {
                        "detections": detections,
                        "count": len(detections),
                        "model_status": "READY" if self._model else "NOT CONFIGURED",
                    }, "module_2")
                else:
                    self.bus.publish("hardware_status", {
                        "module": "M2", "status": "ERROR",
                        "detail": "Gantry camera frame read failed"
                    }, "module_2")
            sleep(0.5)


def train_vehicle_svm(csv_path: str, model_path: str,
                      feature_columns: list[str] | None = None,
                      target_column: str = "vehicle") -> dict:
    import joblib
    import pandas as pd
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

    frame = pd.read_csv(csv_path)
    if feature_columns is None:
        feature_columns = [column for column in frame.columns if column != target_column]
    missing = [column for column in feature_columns + [target_column] if column not in frame.columns]
    if missing:
        raise ValueError(f"Dataset missing columns: {missing}")
    frame = frame.dropna(subset=feature_columns + [target_column])
    x = frame[feature_columns]
    y = frame[target_column]
    if y.nunique() < 2:
        raise ValueError("Target contains fewer than two classes")
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, stratify=y, random_state=42
    )
    pipeline = Pipeline([
        ("scale", StandardScaler()),
        ("classifier", SVC(kernel="rbf", C=2.0, gamma="scale", probability=True)),
    ])
    pipeline.fit(x_train, y_train)
    prediction = pipeline.predict(x_test)
    metrics = {
        "rows_used": int(len(frame)),
        "test_rows": int(len(x_test)),
        "accuracy": round(float(accuracy_score(y_test, prediction)), 4),
        "precision": round(float(precision_score(y_test, prediction, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, prediction, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, prediction, zero_division=0)), 4),
        "dataset": csv_path,
    }
    os.makedirs(os.path.dirname(model_path) or ".", exist_ok=True)
    joblib.dump({
        "model": pipeline,
        "features": feature_columns,
        "metrics": metrics,
    }, model_path)
    return {"status": "TRAINED", "model_path": model_path, "metrics": metrics}


def evaluate_vehicle_boxes(predicted: list[dict], expected: list[dict],
                           iou_threshold: float = 0.5) -> dict:
    def iou(a: dict, b: dict) -> float:
        ax1, ay1 = a["x"], a["y"]
        ax2, ay2 = ax1 + a["width"], ay1 + a["height"]
        bx1, by1 = b["x"], b["y"]
        bx2, by2 = bx1 + b["width"], by1 + b["height"]
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        area_a = a["width"] * a["height"]
        area_b = b["width"] * b["height"]
        union = area_a + area_b - intersection
        return intersection / union if union else 0.0

    matched_expected = set()
    true_positives = 0
    for prediction in predicted:
        for index, label in enumerate(expected):
            if index not in matched_expected and iou(prediction, label) >= iou_threshold:
                matched_expected.add(index)
                true_positives += 1
                break
    false_positives = len(predicted) - true_positives
    false_negatives = len(expected) - len(matched_expected)
    precision = true_positives / len(predicted) if predicted else 0.0
    recall = true_positives / len(expected) if expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "iou_threshold": iou_threshold,
    }
