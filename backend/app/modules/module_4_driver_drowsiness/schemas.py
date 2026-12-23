from pydantic import BaseModel, Field


class DrowsinessConfigUpdate(BaseModel):
    ear_threshold: float = Field(default=0.21, ge=0.05, le=0.50)
    warning_seconds: float = Field(default=0.8, ge=0.1, le=10.0)
    closed_seconds_threshold: float = Field(default=1.5, ge=0.2, le=30.0)
    repeated_blink_window_seconds: float = Field(default=10.0, ge=1.0, le=120.0)
    repeated_blink_threshold: int = Field(default=8, ge=2, le=100)
    alarm_reset_seconds: float = Field(default=1.0, ge=0.1, le=30.0)


class CameraStart(BaseModel):
    camera_index: int = Field(default=0, ge=0, le=20)
