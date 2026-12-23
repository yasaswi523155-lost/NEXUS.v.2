from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Request


router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("")
async def analytics(
    request: Request,
    period: Literal["24h", "7d", "30d"] = "24h",
):
    duration_days = {"24h": 1, "7d": 7, "30d": 30}[period]
    cutoff = (datetime.now(timezone.utc) - timedelta(days=duration_days)).isoformat()
    connection = request.app.state.database.connection
    risk_rows = connection.execute(
        """SELECT category, COUNT(*) FROM risk_assessments
           WHERE timestamp >= ? GROUP BY category""",
        (cutoff,),
    ).fetchall()
    event_count = connection.execute(
        "SELECT COUNT(*) FROM historical_events WHERE timestamp >= ?",
        (cutoff,),
    ).fetchone()[0]
    active_alerts = connection.execute(
        "SELECT COUNT(*) FROM alerts WHERE acknowledged = 0"
    ).fetchone()[0]
    sensor_count = connection.execute(
        "SELECT COUNT(*) FROM sensor_readings WHERE timestamp >= ?",
        (cutoff,),
    ).fetchone()[0]
    sensor_rows = connection.execute(
        """SELECT timestamp, ultrasonic_cm, ldr_raw FROM sensor_readings
           WHERE timestamp >= ? AND sensor_valid = 1
           ORDER BY timestamp DESC LIMIT 200""",
        (cutoff,),
    ).fetchall()
    demo = request.app.state.runtime.snapshot()["demo"]
    demo_history = []
    for event in demo["history"]:
        try:
            event_time = datetime.fromisoformat(event["timestamp"])
        except (KeyError, ValueError):
            continue
        if event_time.tzinfo is None:
            event_time = event_time.replace(tzinfo=timezone.utc)
        if event_time >= datetime.fromisoformat(cutoff):
            demo_history.append(event)
    return {
        "period": period,
        "event_count": event_count,
        "sensor_reading_count": sensor_count,
        "active_alert_count": active_alerts,
        "risk_distribution": {row[0]: row[1] for row in risk_rows},
        "sensor_history": [
            {"timestamp": row[0], "obstacle_cm": row[1], "ldr_raw": row[2], "source": "ESP32"}
            for row in reversed(sensor_rows)
        ],
        "demo_event_count": len(demo_history),
        "demo_alert_count": len(demo["alerts"]),
        "demo_risk_distribution": {
            category: sum(1 for event in demo_history if event.get("risk_category") == category)
            for category in ("LOW", "MODERATE", "HIGH", "CRITICAL")
        },
        "demo_history": demo_history,
        "data_sources": {
            "sensor_history": "validated ESP32 telemetry when available",
            "demo_history": "synthetic simulation; not real measurements",
        },
    }
