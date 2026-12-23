import json
import sqlite3
from pathlib import Path
from typing import Any


def store_anonymous_event(
    database_path: Path,
    event_type: str,
    module: str,
    severity: str | None,
    timestamp: str,
    metadata: dict[str, Any],
) -> int:
    connection = sqlite3.connect(str(database_path))
    try:
        cursor = connection.execute(
            """INSERT INTO historical_events
               (event_type, module, severity, timestamp, anonymous_metadata)
               VALUES (?, ?, ?, ?, ?)""",
            (event_type, module, severity, timestamp, json.dumps(metadata)),
        )
        connection.commit()
        return int(cursor.lastrowid)
    finally:
        connection.close()
