"""SQLite persistence for requirements. Removal is soft so ids are never reused and checks can go stale on removal."""

import sqlite3
from datetime import UTC, datetime

from src.domain.requirements import (
    Priority,
    Requirement,
    RequirementText,
    Source,
    initial_status,
)
from pydantic import TypeAdapter

SCHEMA = """
CREATE TABLE IF NOT EXISTS requirements(
    project_id TEXT NOT NULL, seq INTEGER NOT NULL, text TEXT NOT NULL, priority TEXT NOT NULL,
    source TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    deleted_at TEXT, PRIMARY KEY(project_id, seq));
"""

_text = TypeAdapter(RequirementText)
_priority = TypeAdapter(Priority)
_source = TypeAdapter(Source)


class RequirementNotFound(KeyError):
    pass


def _row(r: sqlite3.Row) -> Requirement:
    return Requirement(
        id=f"REQ-{r['seq']:03d}",
        text=r["text"],
        priority=r["priority"],
        source=r["source"],
        status=r["status"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


class RequirementStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)

    def create(
        self, project_id: str, text: str, priority: Priority, source: Source
    ) -> Requirement:
        text = _text.validate_python(text)
        priority, source = (
            _priority.validate_python(priority),
            _source.validate_python(source),
        )
        now = datetime.now(UTC).isoformat()
        with self._db:
            (seq,) = (
                self._db.execute(  # deleted rows count, so a number is never reused
                    "SELECT COALESCE(MAX(seq), 0) + 1 FROM requirements WHERE project_id = ?",
                    (project_id,),
                ).fetchone()
            )
            self._db.execute(
                "INSERT INTO requirements VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                (
                    project_id,
                    seq,
                    text,
                    priority,
                    source,
                    initial_status(source),
                    now,
                    now,
                ),
            )
        return self.get(project_id, f"REQ-{seq:03d}")

    def _seq(self, req_id: str) -> int:
        try:
            return int(req_id.removeprefix("REQ-"))
        except ValueError:
            raise RequirementNotFound(req_id) from None

    def get(self, project_id: str, req_id: str) -> Requirement:
        row = self._db.execute(
            "SELECT * FROM requirements WHERE project_id = ? AND seq = ? AND deleted_at IS NULL",
            (project_id, self._seq(req_id)),
        ).fetchone()
        if row is None:
            raise RequirementNotFound(req_id)
        return _row(row)

    def list(self, project_id: str) -> list[Requirement]:
        rows = self._db.execute(
            "SELECT * FROM requirements WHERE project_id = ? AND deleted_at IS NULL ORDER BY seq",
            (project_id,),
        ).fetchall()
        return [_row(r) for r in rows]

    def update(
        self,
        project_id: str,
        req_id: str,
        *,
        text: str | None = None,
        priority: Priority | None = None,
    ) -> Requirement:
        current = self.get(project_id, req_id)
        new_text = current.text if text is None else _text.validate_python(text)
        new_priority = _priority.validate_python(priority or current.priority)
        with self._db:
            self._db.execute(
                "UPDATE requirements SET text = ?, priority = ?, updated_at = ? WHERE project_id = ? AND seq = ?",
                (
                    new_text,
                    new_priority,
                    datetime.now(UTC).isoformat(),
                    project_id,
                    self._seq(req_id),
                ),
            )
        return self.get(project_id, req_id)

    def confirm(self, project_id: str, req_id: str) -> Requirement:
        self.get(project_id, req_id)
        with self._db:
            self._db.execute(
                "UPDATE requirements SET status = 'confirmed' WHERE project_id = ? AND seq = ?",
                (project_id, self._seq(req_id)),
            )
        return self.get(project_id, req_id)

    def delete(self, project_id: str, req_id: str) -> None:
        self.get(project_id, req_id)
        with self._db:
            self._db.execute(
                "UPDATE requirements SET deleted_at = ? WHERE project_id = ? AND seq = ?",
                (datetime.now(UTC).isoformat(), project_id, self._seq(req_id)),
            )

    def edited_after(self, project_id: str, since: datetime) -> set[str]:
        """Ids whose text/priority changed, or that were removed, after `since`."""
        rows = self._db.execute(
            "SELECT * FROM requirements WHERE project_id = ?", (project_id,)
        ).fetchall()
        return {
            f"REQ-{r['seq']:03d}"
            for r in rows
            if datetime.fromisoformat(r["updated_at"]) > since
            or (r["deleted_at"] and datetime.fromisoformat(r["deleted_at"]) > since)
        }
