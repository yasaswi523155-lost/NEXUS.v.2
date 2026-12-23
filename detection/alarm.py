from __future__ import annotations

import threading


class AlarmController:
    def __init__(self) -> None:
        self._active = False
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def start(self) -> bool:
        with self._lock:
            if self._active:
                return False
            self._active = True
            self._stop_event.clear()
            self._worker = threading.Thread(target=self._loop, daemon=True)
            self._worker.start()
            return True

    def stop(self) -> bool:
        with self._lock:
            was_active = self._active
            self._active = False
            self._stop_event.set()
            return was_active

    def is_active(self) -> bool:
        return self._active

    def _loop(self) -> None:
        try:
            import winsound

            while self._active and not self._stop_event.is_set():
                winsound.Beep(880, 180)
                self._stop_event.wait(0.25)
        except (ImportError, RuntimeError):
            while self._active and not self._stop_event.is_set():
                self._stop_event.wait(0.25)

    def close(self) -> None:
        self.stop()
