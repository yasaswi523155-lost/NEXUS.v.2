from __future__ import annotations

from collections import deque


class EARCalibrator:
    def __init__(
        self,
        sample_count: int = 30,
        threshold_ratio: float = 0.72,
    ) -> None:
        self.sample_count = sample_count
        self.threshold_ratio = threshold_ratio
        self._open_samples: deque[float] = deque(maxlen=sample_count)
        self._threshold: float | None = None

    def add_open_ear_sample(self, ear: float) -> None:
        if ear > 0:
            self._open_samples.append(ear)

    def is_complete(self) -> bool:
        return len(self._open_samples) >= self.sample_count

    @property
    def progress(self) -> float:
        if self.sample_count <= 0:
            return 1.0
        return min(1.0, len(self._open_samples) / self.sample_count)

    def calculate_threshold(self) -> float:
        if not self._open_samples:
            return 0.21
        mean = sum(self._open_samples) / len(self._open_samples)
        return max(0.12, min(0.40, mean * self.threshold_ratio))

    def calibrated_threshold(self) -> float | None:
        if self.is_complete():
            self._threshold = self.calculate_threshold()
        return self._threshold

    def reset(self) -> None:
        self._open_samples.clear()
        self._threshold = None
