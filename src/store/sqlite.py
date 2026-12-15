"""SQLite persistence for projects, messages, revisions, runs and the append-only event log."""

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from src.domain.events import AgentEvent
from src.domain.models import Message, Part, Project, Revision, RevisionSummary
from src.store.plans import PlanStore
from src.store.preferences import PreferenceStore
from src.store.references import ReferenceStore
from src.store.requirements import RequirementStore
from src.store.settings import SettingsStore

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
    id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL,
    next_part_seq INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS messages(
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL,
    run_id TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revisions(
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, number INTEGER NOT NULL, run_id TEXT,
    summary TEXT NOT NULL, parts_json TEXT NOT NULL, created_at TEXT NOT NULL,
    UNIQUE(project_id, number));
CREATE TABLE IF NOT EXISTS runs(
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(
    run_id TEXT NOT NULL, seq INTEGER NOT NULL, ts TEXT NOT NULL, type TEXT NOT NULL,
    payload_json TEXT NOT NULL, PRIMARY KEY(run_id, seq));
"""

RunStatus = Literal["running", "completed", "failed", "cancelled", "budget_exceeded"]


class RunRow(BaseModel):
    run_id: str
    project_id: str
    status: RunStatus
    created_at: datetime


class ProjectSummary(BaseModel):
    id: str
    name: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    revision_count: int


def _now() -> datetime:
    return datetime.now(UTC)


def _id() -> str:
    return uuid.uuid4().hex


class Store:
    def __init__(self, path: str | Path = ":memory:") -> None:
        # shortcut: one shared connection, short sync queries on the event loop; upgrade to a
        # thread pool / aiosqlite when a query can take long (Postgres milestone).
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        self.requirements = RequirementStore(self._db)
        self.references = ReferenceStore(self._db)
        self.plans = PlanStore(self._db)
        self.preferences = PreferenceStore(self._db)
        self.app_settings = SettingsStore(self._db)

    def close(self) -> None:
        self._db.close()

    # projects and messages
    def create_project(self, name: str) -> Project:
        project = Project(id=_id(), name=name, created_at=_now())
        with self._db:
            self._db.execute(
                "INSERT INTO projects(id, name, created_at) VALUES (?, ?, ?)",
                (project.id, name, project.created_at.isoformat()),
            )
        return project

    def get_project(self, project_id: str) -> Project | None:
        row = self._db.execute(
            "SELECT id, name, created_at FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return Project(**row) if row else None

    def list_projects(self) -> list[ProjectSummary]:
        # updated_at: all timestamps are UTC isoformat strings, so MAX over the text is chronological.
        # shortcut: no pagination, upgrade when a user has hundreds of projects.
        rows = self._db.execute(
            """
            SELECT p.id, p.name, p.created_at,
              (SELECT COUNT(*) FROM messages WHERE project_id = p.id) AS message_count,
              (SELECT COUNT(*) FROM revisions WHERE project_id = p.id) AS revision_count,
              MAX(p.created_at,
                  COALESCE((SELECT MAX(created_at) FROM messages WHERE project_id = p.id), p.created_at),
                  COALESCE((SELECT MAX(created_at) FROM revisions WHERE project_id = p.id), p.created_at),
                  COALESCE((SELECT MAX(created_at) FROM runs WHERE project_id = p.id), p.created_at)
              ) AS updated_at
            FROM projects p ORDER BY updated_at DESC, p.rowid DESC
            """
        ).fetchall()
        return [ProjectSummary(**r) for r in rows]

    def add_message(
        self,
        project_id: str,
        role: Literal["user", "assistant"],
        text: str,
        run_id: str | None = None,
    ) -> Message:
        message = Message(
            id=_id(),
            project_id=project_id,
            role=role,
            text=text,
            run_id=run_id,
            created_at=_now(),
        )
        with self._db:
            self._db.execute(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
                (
                    message.id,
                    project_id,
                    role,
                    text,
                    run_id,
                    message.created_at.isoformat(),
                ),
            )
        return message

    def list_messages(self, project_id: str) -> list[Message]:
        rows = self._db.execute(
            "SELECT * FROM messages WHERE project_id = ? ORDER BY rowid", (project_id,)
        ).fetchall()
        return [Message(**r) for r in rows]

    # revisions
    def allocate_part_id(self, project_id: str) -> str:
        with self._db:
            row = self._db.execute(
                "SELECT next_part_seq FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
            if row is None:
                raise KeyError(project_id)
            (n,) = row
            self._db.execute(
                "UPDATE projects SET next_part_seq = ? WHERE id = ?",
                (n + 1, project_id),
            )
        return f"P-{n:03d}"

    def create_revision(
        self, project_id: str, run_id: str | None, summary: str, parts: list[Part]
    ) -> Revision:
        if self.get_project(project_id) is None:
            raise KeyError(project_id)
        with self._db:
            (number,) = self._db.execute(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM revisions WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            revision = Revision(
                id=_id(),
                number=number,
                run_id=run_id,
                summary=summary,
                parts=parts,
                created_at=_now(),
            )
            self._db.execute(
                "INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    revision.id,
                    project_id,
                    number,
                    run_id,
                    summary,
                    json.dumps([p.model_dump() for p in parts]),
                    revision.created_at.isoformat(),
                ),
            )
        return revision

    def _revision(self, row: sqlite3.Row | None) -> Revision | None:
        if row is None:
            return None
        data = {**row, "parts": json.loads(row["parts_json"])}
        return Revision(
            **{k: v for k, v in data.items() if k not in ("project_id", "parts_json")}
        )

    def current_revision(self, project_id: str) -> Revision | None:
        row = self._db.execute(
            "SELECT * FROM revisions WHERE project_id = ? ORDER BY number DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        return self._revision(row)

    def get_revision(self, project_id: str, number: int) -> Revision | None:
        row = self._db.execute(
            "SELECT * FROM revisions WHERE project_id = ? AND number = ?",
            (project_id, number),
        ).fetchone()
        return self._revision(row)

    def list_revisions(self, project_id: str) -> list[RevisionSummary]:
        rows = self._db.execute(
            "SELECT id, number, run_id, summary, created_at, json_array_length(parts_json) AS parts_count"
            " FROM revisions WHERE project_id = ? ORDER BY number",
            (project_id,),
        ).fetchall()
        return [RevisionSummary(**r) for r in rows]

    # runs
    def create_run(self, project_id: str) -> str:
        run_id = _id()
        with self._db:
            self._db.execute(
                "INSERT INTO runs VALUES (?, ?, 'running', ?)",
                (run_id, project_id, _now().isoformat()),
            )
        return run_id

    def _run_row(self, row: sqlite3.Row) -> RunRow:
        return RunRow(
            run_id=row["id"],
            project_id=row["project_id"],
            status=row["status"],
            created_at=row["created_at"],
        )

    def get_run(self, run_id: str) -> RunRow | None:
        row = self._db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return self._run_row(row) if row else None

    def list_runs(self, project_id: str) -> list[RunRow]:
        rows = self._db.execute(
            "SELECT * FROM runs WHERE project_id = ? ORDER BY rowid", (project_id,)
        ).fetchall()
        return [self._run_row(r) for r in rows]

    def active_run_id(self, project_id: str) -> str | None:
        row = self._db.execute(
            "SELECT id FROM runs WHERE project_id = ? AND status = 'running' ORDER BY rowid LIMIT 1",
            (project_id,),
        ).fetchone()
        return row["id"] if row else None

    def running_run_ids(self) -> list[str]:
        rows = self._db.execute(
            "SELECT id FROM runs WHERE status = 'running' ORDER BY rowid"
        ).fetchall()
        return [r["id"] for r in rows]

    # events
    def append_event(
        self, run_id: str, type: str, payload: dict[str, Any]
    ) -> AgentEvent:
        """Validate, then insert with the next seq; raises ValueError if the run already finished."""
        with self._db:
            run = self._db.execute(
                "SELECT * FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if run is None:
                raise KeyError(run_id)
            if run["status"] != "running":
                raise ValueError(f"run {run_id} already finished")
            (seq,) = self._db.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM events WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            event = AgentEvent(
                seq=seq,
                run_id=run_id,
                project_id=run["project_id"],
                ts=_now(),
                type=type,
                payload=payload,
            )
            self._db.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                (
                    run_id,
                    seq,
                    event.ts.isoformat(),
                    type,
                    event.payload.model_dump_json(),
                ),
            )
            if type == "run.finished":
                self._db.execute(
                    "UPDATE runs SET status = ? WHERE id = ?",
                    (payload["status"], run_id),
                )
        return event

    def list_events(self, run_id: str, after: int = 0) -> list[AgentEvent]:
        run = self._db.execute(
            "SELECT project_id FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
        if run is None:
            return []
        rows = self._db.execute(
            "SELECT * FROM events WHERE run_id = ? AND seq > ? ORDER BY seq",
            (run_id, after),
        ).fetchall()
        return [
            AgentEvent(
                seq=r["seq"],
                run_id=run_id,
                project_id=run["project_id"],
                ts=r["ts"],
                type=r["type"],
                payload=json.loads(r["payload_json"]),
            )
            for r in rows
        ]
