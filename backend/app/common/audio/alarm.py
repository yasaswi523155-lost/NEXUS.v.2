import threading
from typing import Callable


class LaptopAlarm:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = False
        self._stop_requested = threading.Event()
        self._worker = None
        self._volume = 0.7

    def set_volume(self, volume: float) -> float:
        self._volume = max(0.0, min(1.0, float(volume)))
        return self._volume

    def test_alarm(self, duration_seconds: float = 1.0) -> bool:
        if self._worker and self._worker.is_alive():
            return False
        self._stop_requested.clear()
        self._worker = threading.Thread(
            target=self._beep_loop,
            args=(max(0.1, duration_seconds),),
            daemon=True,
        )
        self._worker.start()
        return True

    def start_alarm(self) -> bool:
        with self._lock:
            if self._active:
                return False
            self._active = True
            self._stop_requested.clear()
            self._worker = threading.Thread(target=self._continuous_loop, daemon=True)
            self._worker.start()
            return True

    def stop_alarm(self) -> bool:
        with self._lock:
            was_active = self._active
            self._active = False
            self._stop_requested.set()
            return was_active

    def is_active(self) -> bool:
        return self._active

    def _beep_loop(self, duration: float) -> None:
        if not self._beep(880, 180):
            return
        self._stop_requested.wait(duration)

    def _continuous_loop(self) -> None:
        while self._active and not self._stop_requested.is_set():
            if not self._beep(880, 180):
                self._active = False
                break
            self._stop_requested.wait(0.25)

    def _beep(self, frequency: int, duration_ms: int) -> bool:
        try:
            import winsound
            winsound.Beep(frequency, duration_ms)
            return True
        except (ImportError, RuntimeError):
            try:
                import pygame
                pygame.mixer.init()
                pygame.mixer.music.set_volume(self._volume)
                import io
                import math
                import wave
                import struct
                sample_rate = 22050
                frame_count = int(sample_rate * duration_ms / 1000)
                buffer = io.BytesIO()
                with wave.open(buffer, "wb") as wave_file:
                    wave_file.setnchannels(1)
                    wave_file.setsampwidth(2)
                    wave_file.setframerate(sample_rate)
                    frames = bytearray()
                    for index in range(frame_count):
                        value = int(32767 * self._volume * math.sin(
                            2 * math.pi * frequency * index / sample_rate
                        ))
                        frames.extend(struct.pack("<h", value))
                    wave_file.writeframes(frames)
                buffer.seek(0)
                sound = pygame.mixer.Sound(buffer)
                sound.play()
                threading.Event().wait(duration_ms / 1000)
                return True
            except Exception:
                return False
