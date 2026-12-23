import threading
import logging
from time import monotonic, sleep

import cv2

from backend.app.common.state import RuntimeState
from detection.privacy_filter import blur_frame


logger = logging.getLogger(__name__)


class CameraService:
    def __init__(self, state: RuntimeState, frame_callback=None) -> None:
        self.state = state
        self.frame_callback = frame_callback
        self.capture = None
        self._stop = threading.Event()
        self._thread = None
        self.latest_jpeg = None
        self.index = None

    def list_devices(self) -> list[dict]:
        devices = []
        for index in range(5):
            probe = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if probe.isOpened():
                devices.append({"index": index, "name": f"Camera {index}"})
                probe.release()
        return devices

    def start(self, camera_index: int = 0) -> dict:
        if self._thread and self._thread.is_alive():
            self.stop()
            if self._thread.is_alive():
                self.state.update("camera", {
                    "status": "CAMERA_ERROR",
                    "frame_available": False,
                })
                return self.status()
        self.latest_jpeg = None
        self.index = int(camera_index)
        self.capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not self.capture.isOpened():
            self.capture.release()
            self.capture = None
            self.state.update("camera", {
                "status": "CAMERA_ERROR",
                "camera_index": self.index,
                "frame_available": False,
            })
            self.state.add_event("camera_error", {"camera_index": self.index}, "camera")
            return self.status()
        self._stop.clear()
        self.state.update("camera", {
            "status": "LIVE_CAMERA",
            "camera_index": self.index,
            "frame_available": True,
        })
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self.state.add_event("camera_started", {"camera_index": self.index}, "camera")
        return self.status()

    def stop(self) -> dict:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        if self.capture:
            self.capture.release()
            self.capture = None
        self.latest_jpeg = None
        self.state.update("camera", {
            "status": "NOT_CONFIGURED",
            "frame_available": False,
            "fps": 0.0,
        })
        self.state.add_event("camera_stopped", {}, "camera")
        return self.status()

    def status(self) -> dict:
        return self.state.snapshot()["camera"]

    def get_jpeg(self) -> bytes | None:
        return self.latest_jpeg

    def _run(self) -> None:
        frame_count = 0
        started = monotonic()
        while not self._stop.is_set():
            if self.capture is None:
                break
            ok, frame = self.capture.read()
            if not ok:
                self.latest_jpeg = None
                self.state.update("camera", {"status": "CAMERA_ERROR", "frame_available": False})
                self.state.add_event("camera_frame_error", {}, "camera")
                sleep(0.25)
                continue
            frame_count += 1
            elapsed = monotonic() - started
            fps = frame_count / elapsed if elapsed > 0 else 0.0
            if self.frame_callback:
                try:
                    frame = self.frame_callback(frame)
                except Exception:
                    logger.exception("Privacy camera processing failed; blurring frame")
                    frame = blur_frame(frame)
            success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
            if success:
                self.latest_jpeg = encoded.tobytes()
            self.state.update("camera", {
                "status": "LIVE_CAMERA",
                "frame_available": True,
                "fps": round(fps, 1),
                "last_timestamp": __import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ).isoformat(),
            })
            sleep(0.04)
