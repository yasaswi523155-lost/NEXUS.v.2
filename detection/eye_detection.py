from __future__ import annotations

from collections import deque
from math import dist
from typing import Iterable, Sequence


def calculate_ear(
    landmarks: Iterable,
    eye_points: Sequence[int],
    width: int,
    height: int,
) -> tuple[float, list[tuple[int, int]]]:
    points = [
        (
            int(landmarks[index].x * width),
            int(landmarks[index].y * height),
        )
        for index in eye_points
    ]
    if len(points) != 6:
        return 0.0, points

    p1, p2, p3, p4, p5, p6 = points
    horizontal = dist(p1, p4)
    if horizontal == 0:
        return 0.0, points

    ear = (dist(p2, p6) + dist(p3, p5)) / (2.0 * horizontal)
    return ear, points


class EyeEARProcessor:
    def __init__(self, smoothing_samples: int = 5) -> None:
        self._samples: deque[float] = deque(maxlen=max(1, smoothing_samples))

    def smooth(self, left_ear: float, right_ear: float) -> float:
        if left_ear <= 0 or right_ear <= 0:
            return 0.0
        ear = (left_ear + right_ear) / 2.0
        self._samples.append(ear)
        return sum(self._samples) / len(self._samples)

    def reset(self) -> None:
        self._samples.clear()
