from datetime import datetime, timezone

import cv2

from backend.app.common.audio.alarm import LaptopAlarm
from backend.app.common.state import RuntimeState
from backend.app.modules.module_4_driver_drowsiness.config import DrowsinessConfig
from detection.calibration import EARCalibrator
from detection.drowsiness_detection import DrowsinessAnalyzer
from detection.eye_detection import EyeEARProcessor, calculate_ear
from detection.face_detection import MediaPipeFaceDetector
from detection.privacy_filter import eyes_only_preview
from detection.yolo_face_detector import YOLOFaceDetector

class DrowsinessProcessor:
    def __init__(self, state: RuntimeState, alarm: LaptopAlarm) -> None:
        self.state = state
        self.alarm = alarm
        self.config = DrowsinessConfig()
        self.detector = MediaPipeFaceDetector()
        self.yolo_face_detector = YOLOFaceDetector()
        self.ear_processor = EyeEARProcessor(smoothing_samples=5)
        self.calibrator = EARCalibrator(sample_count=30)
        self.analyzer = DrowsinessAnalyzer(
            ear_threshold=self.config.ear_threshold,
            warning_seconds=self.config.warning_seconds,
            drowsy_seconds=self.config.closed_seconds_threshold,
            repeated_blink_threshold=self.config.repeated_blink_threshold,
        )
        self.history = []
        self._blink_count = 0
        self._drowsiness_alert_count = 0
        self._alert_status = None
        self._simulated_status = None

    @property
    def is_simulated(self) -> bool:
        return self._simulated_status is not None

    def configure(self, values: dict) -> dict:
        configured = self.analyzer.configure(
            ear_threshold=values.get("ear_threshold"),
            warning_seconds=values.get("warning_seconds"),
            drowsy_seconds=values.get("closed_seconds_threshold"),
            repeated_blink_threshold=values.get("repeated_blink_threshold"),
        )
        self.config.ear_threshold = configured["ear_threshold"]
        self.config.warning_seconds = configured["warning_seconds"]
        self.config.closed_seconds_threshold = configured["drowsy_seconds"]
        return self.status()

    def status(self) -> dict:
        return self.state.snapshot()["drowsiness"]

    def process(self, frame):
        yolo_face_detection = self.yolo_face_detector.detect(frame)
        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        faces = self.detector.process_all(rgb)
        landmarks = faces[0] if len(faces) == 1 else None
        ear = 0.0
        left_points = []
        right_points = []

        if landmarks:
            left_ear, left_points = calculate_ear(
                landmarks, self.detector.LEFT_EYE, width, height
            )
            right_ear, right_points = calculate_ear(
                landmarks, self.detector.RIGHT_EYE, width, height
            )
            ear = self.ear_processor.smooth(left_ear, right_ear)

            if (
                ear >= self.analyzer.ear_threshold
                and ear > 0
                and not self.calibrator.is_complete()
            ):
                self.calibrator.add_open_ear_sample(ear)
                self.analyzer.configure(
                    ear_threshold=self.calibrator.calculate_threshold()
                )
            elif self.calibrator.is_complete():
                threshold = self.calibrator.calibrated_threshold()
                if threshold is not None:
                    self.analyzer.configure(ear_threshold=threshold)

        if self._simulated_status is not None:
            result = self._apply_simulated_status()
        else:
            result = self.analyzer.analyze(ear, landmarks is not None)

        if result["blink_detected"]:
            self._blink_count += 1
        status = result["status"]
        drowsy = status == "DROWSY"
        if drowsy and self._alert_status != "DROWSY":
            self._drowsiness_alert_count += 1
        self._alert_status = status

        if drowsy:
            self.alarm.start_alarm()
        else:
            self.alarm.stop_alarm()

        timestamp = datetime.now(timezone.utc).isoformat()
        eye_status = result["eye_status"]
        closure = result["closed_duration"]
        self.state.update("drowsiness", {
            "face_detected": (
                landmarks is not None
                and status != "FACE_NOT_DETECTED"
                and status != "CAMERA_DISCONNECTED"
            ),
            "left_eye": eye_status,
            "right_eye": eye_status,
            "ear": round(ear, 4) if ear > 0 else None,
            "eye_status": eye_status,
            "blink_detected": result["blink_detected"],
            "blink_count": self._blink_count,
            "drowsiness_alert_count": self._drowsiness_alert_count,
            "drowsiness_detected": drowsy,
            "camera_connected": True,
            "eye_closure_duration": round(closure, 2),
            "status": status,
            "confidence": round(min(1.0, width / 200), 2) if landmarks else None,
            "fps": self.state.snapshot()["camera"]["fps"],
            "last_timestamp": timestamp,
            "alarm_active": self.alarm.is_active(),
            "yolo_face_detection": yolo_face_detection,
        })
        self.history.append({
            "timestamp": timestamp,
            "status": status,
            "ear": round(ear, 4) if ear > 0 else None,
            "closed_duration": round(closure, 2),
            "blink_detected": result["blink_detected"],
            "simulated": self._simulated_status is not None,
        })
        self.history = self.history[-200:]

        return eyes_only_preview(frame, faces)

    def set_simulated_status(self, scenario: str | None) -> dict:
        valid = {
            "NORMAL": "NORMAL",
            "NORMAL_BLINK": "NORMAL_BLINK",
            "WARNING": "WARNING",
            "PROLONGED_CLOSURE": "PROLONGED_CLOSURE",
            "DROWSY": "DROWSY",
            "FACE_NOT_DETECTED": "FACE_NOT_DETECTED",
            "CAMERA_DISCONNECTED": "CAMERA_DISCONNECTED",
        }
        if scenario is not None and scenario not in valid:
            raise ValueError("Unknown drowsiness simulation scenario")
        self._simulated_status = valid.get(scenario)
        if self._simulated_status is not None:
            result = self._apply_simulated_status()
            timestamp = datetime.now(timezone.utc).isoformat()
            drowsy = result["status"] == "DROWSY"
            face_detected = result["status"] not in {
                "FACE_NOT_DETECTED",
                "CAMERA_DISCONNECTED",
            }
            camera_connected = result["status"] != "CAMERA_DISCONNECTED"
            if drowsy:
                self.alarm.start_alarm()
                if self._alert_status != "DROWSY":
                    self._drowsiness_alert_count += 1
                self._alert_status = "DROWSY"
            else:
                self.alarm.stop_alarm()
            if result["blink_detected"]:
                self._blink_count += 1
            self.state.update("drowsiness", {
                "face_detected": face_detected,
                "left_eye": result["eye_status"],
                "right_eye": result["eye_status"],
                "ear": None,
                "eye_status": result["eye_status"],
                "blink_detected": result["blink_detected"],
                "blink_count": self._blink_count,
                "drowsiness_alert_count": self._drowsiness_alert_count,
                "drowsiness_detected": drowsy,
                "camera_connected": camera_connected,
                "eye_closure_duration": result["closed_duration"],
                "status": result["status"],
                "confidence": None,
                "last_timestamp": timestamp,
                "alarm_active": self.alarm.is_active(),
            })
        else:
            self.alarm.stop_alarm()
            self.state.update("drowsiness", {
                "status": "NO_FACE",
                "face_detected": False,
                "camera_connected": False,
                "drowsiness_detected": False,
                "alarm_active": False,
                "eye_status": "UNKNOWN",
                "eye_closure_duration": 0.0,
                "ear": None,
            })
        return self.status()

    def get_history(self) -> list[dict]:
        return list(reversed(self.history[-50:]))

    def reset_simulation(self) -> dict:
        self._simulated_status = None
        self.analyzer.reset()
        self.ear_processor.reset()
        self._blink_count = 0
        self._drowsiness_alert_count = 0
        self._alert_status = None
        self.state.update("drowsiness", {
            "face_detected": False,
            "left_eye": "UNKNOWN",
            "right_eye": "UNKNOWN",
            "eye_closure_duration": 0.0,
            "ear": None,
            "eye_status": "UNKNOWN",
            "blink_detected": False,
            "blink_count": 0,
            "drowsiness_alert_count": 0,
            "drowsiness_detected": False,
            "camera_connected": False,
            "status": "NO_FACE",
            "confidence": None,
            "alarm_active": False,
            "manual_blink_test": False,
        })
        return self.status()

    def close(self) -> None:
        self.detector.close()
        self.yolo_face_detector.close()
        self.alarm.stop_alarm()

    def _apply_simulated_status(self) -> dict:
        scenario = self._simulated_status
        values = {
            "NORMAL_BLINK": (
                "NORMAL",
                "OPEN",
                0.0,
                True,
            ),
            "WARNING": (
                "WARNING",
                "CLOSED",
                0.9,
                False,
            ),
            "PROLONGED_CLOSURE": (
                "WARNING",
                "CLOSED",
                1.2,
                False,
            ),
            "DROWSY": (
                "DROWSY",
                "CLOSED",
                2.0,
                False,
            ),
            "FACE_NOT_DETECTED": (
                "FACE_NOT_DETECTED",
                "UNKNOWN",
                0.0,
                False,
            ),
            "CAMERA_DISCONNECTED": (
                "CAMERA_DISCONNECTED",
                "UNKNOWN",
                0.0,
                False,
            ),
        }
        status, eye_status, closed_duration, blink_detected = values.get(
            scenario,
            ("NORMAL", "OPEN", 0.0, False),
        )
        return {
            "status": status,
            "eye_status": eye_status,
            "closed_duration": closed_duration,
            "blink_detected": blink_detected,
        }
