"""SQLite persistence for the project's working plan: one ordered step list per project, replaced as a whole."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS plans(
    project_id TEXT PRIMARY KEY, steps_json TEXT NOT NULL, updated_at TEXT NOT NULL);
"""


class PlanStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)

    def get(self, project_id: str) -> list[dict[str, Any]] | None:
        row = self._db.execute(
            "SELECT steps_json FROM plans WHERE project_id = ?", (project_id,)
        ).fetchone()
        return json.loads(row["steps_json"]) if row else None

    def save(self, project_id: str, steps: list[dict[str, Any]]) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO plans VALUES (?, ?, ?) ON CONFLICT(project_id) DO UPDATE SET "
                "steps_json = excluded.steps_json, updated_at = excluded.updated_at",
                (project_id, json.dumps(steps), datetime.now(UTC).isoformat()),
            )
