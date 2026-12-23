from __future__ import annotations

from collections import deque
from time import monotonic


class BlinkDetector:
    def __init__(
        self,
        minimum_closed_seconds: float = 0.08,
        maximum_blink_seconds: float = 0.8,
        repeated_window_seconds: float = 10.0,
        repeated_blink_threshold: int = 8,
    ) -> None:
        self.minimum_closed_seconds = minimum_closed_seconds
        self.maximum_blink_seconds = maximum_blink_seconds
        self.repeated_window_seconds = repeated_window_seconds
        self.repeated_blink_threshold = repeated_blink_threshold
        self._closed_since: float | None = None
        self._blink_times: deque[float] = deque()
        self.blink_count = 0
        self.blink_detected = False

    def update(self, eyes_closed: bool, now: float | None = None) -> bool:
        current = monotonic() if now is None else now
        self.blink_detected = False

        if eyes_closed:
            if self._closed_since is None:
                self._closed_since = current
            return False

        if self._closed_since is not None:
            duration = current - self._closed_since
            self._closed_since = None
            if self.minimum_closed_seconds <= duration <= self.maximum_blink_seconds:
                self.blink_count += 1
                self._blink_times.append(current)
                self.blink_detected = True

        cutoff = current - self.repeated_window_seconds
        while self._blink_times and self._blink_times[0] < cutoff:
            self._blink_times.popleft()
        return self.blink_detected

    def repeated_blink_count(self) -> int:
        return len(self._blink_times)

    def possible_repeated_blinks(self) -> bool:
        return len(self._blink_times) >= self.repeated_blink_threshold

    def closure_duration(self, now: float | None = None) -> float:
        if self._closed_since is None:
            return 0.0
        current = monotonic() if now is None else now
        return max(0.0, current - self._closed_since)

    def reset(self) -> None:
        self._closed_since = None
        self.blink_detected = False
