from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel


router = APIRouter(prefix="/api/alerts", tags=["alerts"])


class AlertCreate(BaseModel):
    device_id: str | None = None
    category: str
    severity: str
    title: str
    message: str


@router.get("")
async def list_alerts(request: Request, acknowledged: bool | None = None, limit: int = 100):
    sql = """SELECT id, device_id, category, severity, title, message, acknowledged, timestamp
             FROM alerts"""
    parameters = []
    if acknowledged is not None:
        sql += " WHERE acknowledged = ?"
        parameters.append(int(acknowledged))
    sql += " ORDER BY id DESC LIMIT ?"
    parameters.append(limit)
    rows = request.app.state.database.connection.execute(sql, parameters).fetchall()
    return [
        {
            "id": row[0],
            "device_id": row[1],
            "category": row[2],
            "severity": row[3],
            "title": row[4],
            "message": row[5],
            "acknowledged": bool(row[6]),
            "timestamp": row[7],
        }
        for row in rows
    ]


@router.post("")
async def create_alert(request: Request, alert: AlertCreate):
    timestamp = datetime.now(timezone.utc).isoformat()
    cursor = request.app.state.database.connection.execute(
        """INSERT INTO alerts
           (device_id, category, severity, title, message, acknowledged, timestamp)
           VALUES (?, ?, ?, ?, ?, 0, ?)""",
        (alert.device_id, alert.category, alert.severity, alert.title, alert.message, timestamp),
    )
    request.app.state.database.connection.commit()
    return {"id": cursor.lastrowid, "acknowledged": False, "timestamp": timestamp}


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(request: Request, alert_id: int):
    cursor = request.app.state.database.connection.execute(
        "UPDATE alerts SET acknowledged = 1 WHERE id = ?",
        (alert_id,),
    )
    request.app.state.database.connection.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"id": alert_id, "acknowledged": True}
