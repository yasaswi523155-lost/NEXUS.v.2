from __future__ import annotations

from time import monotonic

from .blink_detection import BlinkDetector


class DrowsinessAnalyzer:
    def __init__(
        self,
        ear_threshold: float = 0.21,
        warning_seconds: float = 0.8,
        drowsy_seconds: float = 1.5,
        repeated_blink_threshold: int = 8,
    ) -> None:
        self.ear_threshold = ear_threshold
        self.warning_seconds = warning_seconds
        self.drowsy_seconds = drowsy_seconds
        self.blinks = BlinkDetector(
            repeated_blink_threshold=repeated_blink_threshold,
        )
        self._closed_since: float | None = None
        self._failure_count = 0
        self._failure_limit = 3

    def analyze(
        self,
        ear: float,
        face_detected: bool,
        now: float | None = None,
    ) -> dict:
        current = monotonic() if now is None else now

        if not face_detected:
            self._failure_count += 1
            self.blinks.reset()
            self._closed_since = None
            if self._failure_count >= self._failure_limit:
                return self._result("FACE_NOT_DETECTED", "UNKNOWN", 0.0)
            return self._result("DETECTING", "UNKNOWN", 0.0)

        self._failure_count = 0
        eyes_closed = ear > 0 and ear < self.ear_threshold
        eye_status = "CLOSED" if eyes_closed else "OPEN" if ear > 0 else "UNKNOWN"
        blink_detected = self.blinks.update(eyes_closed, current)

        if eyes_closed:
            if self._closed_since is None:
                self._closed_since = current
            closed_duration = current - self._closed_since
        else:
            self._closed_since = None
            closed_duration = 0.0

        if closed_duration >= self.drowsy_seconds:
            status = "DROWSY"
        elif closed_duration >= self.warning_seconds:
            status = "WARNING"
        elif self.blinks.possible_repeated_blinks():
            status = "POSSIBLE_DROWSINESS"
        elif eye_status == "OPEN":
            status = "NORMAL"
        else:
            status = "WARNING"

        return self._result(status, eye_status, closed_duration, blink_detected)

    def configure(
        self,
        ear_threshold: float | None = None,
        warning_seconds: float | None = None,
        drowsy_seconds: float | None = None,
        repeated_blink_threshold: int | None = None,
    ) -> dict:
        if ear_threshold is not None:
            self.ear_threshold = max(0.05, min(0.50, ear_threshold))
        if warning_seconds is not None:
            self.warning_seconds = max(0.1, warning_seconds)
        if drowsy_seconds is not None:
            self.drowsy_seconds = max(
                self.warning_seconds,
                drowsy_seconds,
            )
        if repeated_blink_threshold is not None:
            self.blinks.repeated_blink_threshold = max(
                2,
                repeated_blink_threshold,
            )
        return {
            "ear_threshold": self.ear_threshold,
            "warning_seconds": self.warning_seconds,
            "drowsy_seconds": self.drowsy_seconds,
            "repeated_blink_threshold": (
                self.blinks.repeated_blink_threshold
            ),
        }

    def reset(self) -> None:
        self._closed_since = None
        self._failure_count = 0
        self.blinks.reset()

    def _result(
        self,
        status: str,
        eye_status: str,
        closed_duration: float,
        blink_detected: bool = False,
    ) -> dict:
        return {
            "status": status,
            "eye_status": eye_status,
            "blink_detected": blink_detected,
            "closed_duration": round(closed_duration, 2),
        }
