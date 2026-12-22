from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field


router = APIRouter(prefix="/api/configuration", tags=["configuration"])


class ConfigurationUpdate(BaseModel):
    key: str = Field(min_length=1, max_length=128)
    value: str = Field(min_length=1, max_length=4096)


@router.get("")
async def list_configuration(request: Request):
    rows = request.app.state.database.connection.execute(
        "SELECT key, value, updated_at FROM system_configuration ORDER BY key"
    ).fetchall()
    return [{"key": row[0], "value": row[1], "updated_at": row[2]} for row in rows]


@router.put("")
async def update_configuration(request: Request, update: ConfigurationUpdate):
    timestamp = datetime.now(timezone.utc).isoformat()
    request.app.state.database.connection.execute(
        """INSERT INTO system_configuration (key, value, updated_at)
           VALUES (?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
        (update.key, update.value, timestamp),
    )
    request.app.state.database.connection.commit()
    return {"key": update.key, "value": update.value, "updated_at": timestamp}
