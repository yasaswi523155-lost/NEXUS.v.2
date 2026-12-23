from __future__ import annotations

import importlib.util
import math
import threading
from collections import deque
from time import sleep
from typing import Iterable

try:
    from .config_and_bus import EventBus, HardwareConfig
except ImportError:
    from config_and_bus import EventBus, HardwareConfig


def euclidean(a, b) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


class DrowsinessMonitor:
    LEFT_EYE = (33, 160, 158, 133, 153, 144)
    RIGHT_EYE = (362, 385, 387, 263, 373, 380)
    MOUTH = (61, 291, 0, 17, 269, 405)

    def __init__(self, bus: EventBus, config: HardwareConfig) -> None:
        self.bus = bus
        self.config = config
        self._stop = threading.Event()
        self._eye_history = deque(maxlen=100)
        self._baseline = None
        self._critical_frames = 0
        self._early_frames = 0
        self._current_state = "OCCLUDED"

    def start(self) -> None:
        if importlib.util.find_spec("cv2") is None:
            self.bus.publish("module_status", {
                "module": "M4", "status": "NOT CONFIGURED",
                "detail": "OpenCV not installed"
            }, "module_4")
            return
        if importlib.util.find_spec("mediapipe") is None:
            self.bus.publish("module_status", {
                "module": "M4", "status": "NOT CONFIGURED",
                "detail": "MediaPipe face landmarks not installed"
            }, "module_4")
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)

    def calibrate_baseline(self, ear_samples: Iterable[float]) -> float:
        values = [float(value) for value in ear_samples if math.isfinite(float(value))]
        if len(values) < 30:
            raise ValueError("At least 30 alert-state EAR samples are required")
        values.sort()
        self._baseline = values[len(values) // 2]
        self._eye_history.clear()
        self._eye_history.extend(values[-100:])
        return round(self._baseline, 4)

    @staticmethod
    def ear(points: Iterable) -> float:
        p = list(points)
        if len(p) != 6:
            return 0.0
        vertical1 = euclidean(p[1], p[5])
        vertical2 = euclidean(p[2], p[4])
        horizontal = euclidean(p[0], p[3])
        return (vertical1 + vertical2) / (2.0 * horizontal) if horizontal else 0.0

    @staticmethod
    def mar(points: Iterable) -> float:
        p = list(points)
        if len(p) != 6:
            return 0.0
        vertical1 = euclidean(p[1], p[4])
        vertical2 = euclidean(p[2], p[5])
        horizontal = euclidean(p[0], p[3])
        return (vertical1 + vertical2) / (2.0 * horizontal) if horizontal else 0.0

    def _landmark_points(self, landmarks, indexes, width, height):
        return [(landmarks[index].x * width, landmarks[index].y * height) for index in indexes]

    def evaluate_face(self, landmarks, width: int, height: int) -> dict:
        left = self._landmark_points(landmarks, self.LEFT_EYE, width, height)
        right = self._landmark_points(landmarks, self.RIGHT_EYE, width, height)
        mouth = self._landmark_points(landmarks, self.MOUTH, width, height)
        ear_value = (self.ear(left) + self.ear(right)) / 2.0
        mar_value = self.mar(mouth)
        head_pose = "FORWARD"
        try:
            cv2 = importlib.import_module("cv2")
            image_points = [
                (landmarks[1].x * width, landmarks[1].y * height),
                (landmarks[152].x * width, landmarks[152].y * height),
                (landmarks[33].x * width, landmarks[33].y * height),
                (landmarks[263].x * width, landmarks[263].y * height),
                (landmarks[61].x * width, landmarks[61].y * height),
                (landmarks[291].x * width, landmarks[291].y * height),
            ]
            import numpy as np
            model_points = np.array([
                (0.0, 0.0, 0.0),
                (0.0, -63.6, -12.5),
                (-43.3, 32.7, -26.0),
                (43.3, 32.7, -26.0),
                (-28.9, -28.9, -24.1),
                (28.9, -28.9, -24.1),
            ], dtype=np.float64)
            focal = width
            camera_matrix = np.array([
                [focal, 0, width / 2],
                [0, focal, height / 2],
                [0, 0, 1],
            ], dtype=np.float64)
            success, rotation, _ = cv2.solvePnP(
                model_points,
                np.array(image_points, dtype=np.float64),
                camera_matrix,
                None,
                flags=cv2.SOLVEPNP_ITERATIVE,
            )
            if success:
                rotation_matrix, _ = cv2.Rodrigues(rotation)
                pose_angles = cv2.RQDecomp3x3(rotation_matrix)[0]
                yaw = float(pose_angles[1])
                head_pose = "FORWARD" if abs(yaw) < 12 else ("LEFT" if yaw > 0 else "RIGHT")
        except Exception:
            head_pose = "UNKNOWN"
        gaze = "CENTER"
        if len(landmarks) > 473:
            left_iris = (landmarks[468].x, landmarks[468].y)
            left_eye_left = left[0][0] / width
            left_eye_right = left[3][0] / width
            eye_width = max(left_eye_right - left_eye_left, 0.001)
            iris_ratio = (left_iris[0] - left_eye_left) / eye_width
            gaze = "LEFT" if iris_ratio < 0.35 else (
                "RIGHT" if iris_ratio > 0.65 else "CENTER"
            )

        if self._baseline is None:
            self._eye_history.append(ear_value)
            if len(self._eye_history) >= 30:
                values = sorted(self._eye_history)
                self._baseline = values[len(values) // 2]

        threshold = max(0.18, (self._baseline or ear_value) * 0.75)
        eyes_closed = ear_value < threshold
        prolonged = mar_value > 0.65
        self._eye_history.append(ear_value)
        closed_count = sum(1 for value in list(self._eye_history)[-30:]
                           if value < threshold)
        perclos = closed_count / min(30, len(self._eye_history))

        if eyes_closed:
            self._critical_frames += 1
            self._early_frames += 1
        else:
            self._critical_frames = max(0, self._critical_frames - 1)
            self._early_frames = max(0, self._early_frames - 1)

        if self._critical_frames >= 20 or (perclos > 0.40 and self._critical_frames >= 8):
            state = "CRITICAL_DROWSINESS"
        elif self._early_frames >= 8 or perclos > 0.25 or prolonged:
            state = "EARLY_FATIGUE"
        else:
            state = "ALERT"

        if state != self._current_state:
            self._current_state = state
            self.bus.publish("drowsiness", {
                "state": state,
                "ear": round(ear_value, 3),
                "mar": round(mar_value, 3),
                "perclos": round(perclos, 3),
                "head_pose": head_pose,
                "gaze": gaze,
                "identity_tracking": False,
                "trigger_local_alert": state == "CRITICAL_DROWSINESS",
            }, "module_4")
        return {
            "state": state,
            "ear": round(ear_value, 3),
            "mar": round(mar_value, 3),
            "perclos": round(perclos, 3),
        }

    def _run(self) -> None:
        cv2 = importlib.import_module("cv2")
        import mediapipe as mp
        capture = cv2.VideoCapture(self.config.dashboard_camera_index)
        if not capture.isOpened():
            self.bus.publish("hardware_status", {
                "module": "M4", "status": "DISCONNECTED",
                "detail": "Driver camera unavailable"
            }, "module_4")
            return
        face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        try:
            while not self._stop.is_set():
                ok, frame = capture.read()
                if not ok:
                    sleep(0.5)
                    continue
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = face_mesh.process(rgb)
                if not result.multi_face_landmarks:
                    self._critical_frames = 0
                    self._early_frames = 0
                    self._current_state = "OCCLUDED"
                    self.bus.publish("drowsiness", {
                        "state": "OCCLUDED",
                        "ear": None,
                        "mar": None,
                        "perclos": None,
                        "head_pose": "UNKNOWN",
                        "gaze": "unknown",
                        "identity_tracking": False,
                        "trigger_local_alert": False,
                    }, "module_4")
                else:
                    height, width = frame.shape[:2]
                    self.evaluate_face(result.multi_face_landmarks[0].landmark, width, height)
                sleep(0.05)
        finally:
            face_mesh.close()
            capture.release()
