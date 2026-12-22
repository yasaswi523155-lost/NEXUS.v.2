from backend.app.common.audio.alarm import LaptopAlarm
from backend.app.common.camera.camera_service import CameraService
from backend.app.common.state import RuntimeState
from backend.app.modules.module_4_driver_drowsiness.processor import DrowsinessProcessor


class DrowsinessService:
    def __init__(self, state: RuntimeState) -> None:
        self.state = state
        self.alarm = LaptopAlarm()
        self.processor = DrowsinessProcessor(state, self.alarm)
        self.camera = CameraService(state, frame_callback=self.processor.process)

    def start_camera(self, camera_index: int = 0) -> dict:
        return self.camera.start(camera_index)

    def stop_camera(self) -> dict:
        self.camera.stop()
        self.state.update("drowsiness", {
            "status": "CAMERA_DISCONNECTED",
            "face_detected": False,
            "left_eye": "UNKNOWN",
            "right_eye": "UNKNOWN",
            "ear": None,
            "eye_status": "UNKNOWN",
            "blink_detected": False,
            "camera_connected": False,
            "eye_closure_duration": 0.0,
            "alarm_active": False,
            "drowsiness_detected": False,
        })
        self.alarm.stop_alarm()
        return self.status()

    def status(self) -> dict:
        snapshot = self.state.snapshot()
        snapshot["drowsiness"]["alarm_active"] = self.alarm.is_active()
        return snapshot["drowsiness"]

    def configure(self, values: dict) -> dict:
        return self.processor.configure(values)

    def set_manual_blink_test(self, enabled: bool) -> dict:
        self.state.update("drowsiness", {"manual_blink_test": bool(enabled)})
        self.state.add_event(
            "manual_blink_test_changed",
            {"enabled": bool(enabled)},
            "m4",
        )
        return self.status()

    def test_blink_alarm(self) -> dict:
        accepted = self.alarm.test_alarm(0.5)
        self.state.add_event("test_blink_alarm", {"accepted": accepted}, "m4")
        return {"accepted": accepted, "alarm_active": accepted}

    def test_alarm(self) -> dict:
        accepted = self.alarm.test_alarm(1.0)
        self.state.add_event("test_alarm", {"accepted": accepted}, "m4")
        return {"accepted": accepted, "alarm_active": accepted}

    def stop_alarm(self) -> dict:
        stopped = self.alarm.stop_alarm()
        self.state.update("drowsiness", {"alarm_active": False})
        self.state.add_event("alarm_stopped", {"stopped": stopped}, "m4")
        return {"stopped": stopped, "alarm_active": False}

    def close(self) -> None:
        self.camera.stop()
        self.processor.close()

    def set_simulated_status(self, scenario: str | None) -> dict:
        try:
            result = self.processor.set_simulated_status(scenario)
        except ValueError as error:
            raise ValueError(str(error)) from error
        self.state.add_event(
            "drowsiness_simulation_changed",
            {"scenario": scenario},
            "m4",
        )
        return result

    def reset_simulation(self) -> dict:
        self.alarm.stop_alarm()
        result = self.processor.reset_simulation()
        self.state.add_event("drowsiness_simulation_reset", {}, "m4")
        return result

    def history(self) -> list[dict]:
        return self.processor.get_history()
