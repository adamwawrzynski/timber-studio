"""Non-secret app settings and one-run approvals. Keys are never stored here."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY, value_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approvals(
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, run_id TEXT, created_at TEXT NOT NULL);
"""


class SettingsStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)

    def load(self) -> dict[str, Any]:
        rows = self._db.execute("SELECT key, value_json FROM app_settings").fetchall()
        return {r["key"]: json.loads(r["value_json"]) for r in rows}

    def save(self, values: dict[str, Any]) -> None:
        with self._db:
            for key, value in values.items():
                self._db.execute(
                    "INSERT INTO app_settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json",
                    (key, json.dumps(value)),
                )

    def grant_approval(self, project_id: str) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO approvals(project_id, run_id, created_at) VALUES (?, NULL, ?)",
                (project_id, datetime.now(UTC).isoformat()),
            )

    def approved_for_run(self, project_id: str, run_id: str) -> bool:
        """True if an approval is bound to this run, binding the oldest free one on first use."""
        with self._db:
            if self._db.execute(
                "SELECT 1 FROM approvals WHERE project_id = ? AND run_id = ?",
                (project_id, run_id),
            ).fetchone():
                return True
            row = self._db.execute(
                "SELECT id FROM approvals WHERE project_id = ? AND run_id IS NULL ORDER BY id LIMIT 1",
                (project_id,),
            ).fetchone()
            if row is None:
                return False
            self._db.execute(
                "UPDATE approvals SET run_id = ? WHERE id = ?", (run_id, row["id"])
            )
            return True
