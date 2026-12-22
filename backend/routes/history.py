import csv
import io
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse


router = APIRouter(prefix="/api", tags=["history"])


@router.get("/logs")
async def logs(
    request: Request,
    event_type: str | None = None,
    module: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
):
    clauses = []
    parameters = []
    if event_type:
        clauses.append("event_type = ?")
        parameters.append(event_type)
    if module:
        clauses.append("module = ?")
        parameters.append(module)
    sql = "SELECT id, event_type, module, severity, timestamp, anonymous_metadata FROM historical_events"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id DESC LIMIT ?"
    parameters.append(limit)
    rows = request.app.state.database.connection.execute(sql, parameters).fetchall()
    return [
        {
            "id": row[0],
            "event_type": row[1],
            "module": row[2],
            "severity": row[3],
            "timestamp": row[4],
            "anonymous_metadata": json.loads(row[5]),
        }
        for row in rows
    ]


@router.get("/logs.csv")
async def logs_csv(request: Request):
    rows = request.app.state.database.connection.execute(
        """SELECT id, event_type, module, severity, timestamp, anonymous_metadata
           FROM historical_events ORDER BY id DESC"""
    ).fetchall()
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["id", "event_type", "module", "severity", "timestamp", "anonymous_metadata"])
    writer.writerows(rows)
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="nexus-events.csv"'},
    )
