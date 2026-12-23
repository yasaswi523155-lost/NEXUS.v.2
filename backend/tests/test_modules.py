from datetime import datetime, timedelta, timezone

from backend.modules.m1_low_visibility import assess_low_visibility
from backend.modules.m3_accident_risk import estimate_risk


def test_low_visibility_missing_and_invalid_values():
    assert assess_low_visibility(None, False)["status"] == "UNKNOWN"
    assert assess_low_visibility(5000, True)["status"] == "UNKNOWN"


def test_low_visibility_does_not_claim_fog():
    result = assess_low_visibility(300, True)
    assert result["lighting"] == "NIGHT"
    assert result["fog_claim"] is False


def test_risk_unknown_when_stale():
    stale = datetime.now(timezone.utc) - timedelta(seconds=30)
    result = estimate_risk({
        "timestamp": stale,
        "sensor_validity": {"ultrasonic": True, "mpu6050_accel": True, "mpu6050_gyro": True, "ldr": True},
    })
    assert result["category"] == "UNKNOWN"


def test_risk_obstacle_and_acceleration():
    result = estimate_risk({
        "timestamp": datetime.now(timezone.utc),
        "ultrasonic": {"distance_cm": 15.0},
        "acceleration": {"x_g": 2.0, "y_g": 1.0, "z_g": 1.0},
        "gyroscope": None,
        "ldr_raw": 3000,
        "sensor_validity": {
            "ultrasonic": True,
            "mpu6050_accel": True,
            "mpu6050_gyro": False,
            "ldr": True,
        },
    })
    assert result["category"] == "MEDIUM"
    assert any("20 cm" in reason for reason in result["reasons"])
