from __future__ import annotations

from threading import Event
from typing import Callable

import cv2


class CameraManager:
    def __init__(self) -> None:
        self.capture: cv2.VideoCapture | None = None
        self.stop_event = Event()

    def open(self, camera_index: int = 0) -> bool:
        if self.is_open():
            self.close()
        self.capture = cv2.VideoCapture(camera_index)
        self.stop_event.clear()
        return self.capture.isOpened()

    def is_open(self) -> bool:
        return self.capture is not None and self.capture.isOpened()

    def read(self) -> tuple[bool, object | None]:
        if not self.is_open():
            return False, None
        return self.capture.read()

    def close(self) -> None:
        self.stop_event.set()
        if self.capture is not None:
            self.capture.release()
            self.capture = None

    def run(self, frame_callback: Callable[[object], object]) -> None:
        while not self.stop_event.is_set():
            success, frame = self.read()
            if not success:
                break
            frame_callback(frame)
