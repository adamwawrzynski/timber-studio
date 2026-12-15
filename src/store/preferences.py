"""SQLite persistence for user preferences. Removal is soft so ids are never reused and rejected text is not re-proposed."""

from __future__ import (
    annotations,
)  # the `list` method shadows the builtin in annotations

import sqlite3
from datetime import UTC, datetime

from pydantic import TypeAdapter

from src.domain.preferences import (
    Category,
    Evidence,
    Preference,
    PreferenceText,
    PrefSource,
    PrefStatus,
    initial_status,
    normalise,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences(
    seq INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, category TEXT NOT NULL,
    source TEXT NOT NULL, status TEXT NOT NULL, project_id TEXT, message_id TEXT,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT);
"""

_text = TypeAdapter(PreferenceText)
_category = TypeAdapter(Category)
_source = TypeAdapter(PrefSource)


class PreferenceNotFound(KeyError):
    pass


def _row(r: sqlite3.Row) -> Preference:
    evidence = (
        Evidence(project_id=r["project_id"], message_id=r["message_id"])
        if r["project_id"]
        else None
    )
    return Preference(
        id=f"PREF-{r['seq']:03d}",
        text=r["text"],
        category=r["category"],
        source=r["source"],
        status=r["status"],
        evidence=evidence,
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


class PreferenceStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)

    def create(
        self,
        text: str,
        category: Category,
        source: PrefSource,
        evidence: Evidence | None = None,
    ) -> Preference:
        text = _text.validate_python(text)
        category, source = (
            _category.validate_python(category),
            _source.validate_python(source),
        )
        now = datetime.now(UTC).isoformat()
        with self._db:
            cur = self._db.execute(
                "INSERT INTO preferences(text, category, source, status, project_id, message_id, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    text,
                    category,
                    source,
                    initial_status(source),
                    evidence.project_id if evidence else None,
                    evidence.message_id if evidence else None,
                    now,
                    now,
                ),
            )
        return self.get(f"PREF-{cur.lastrowid:03d}")

    def _seq(self, pref_id: str) -> int:
        try:
            return int(pref_id.removeprefix("PREF-"))
        except ValueError:
            raise PreferenceNotFound(pref_id) from None

    def get(self, pref_id: str) -> Preference:
        row = self._db.execute(
            "SELECT * FROM preferences WHERE seq = ? AND deleted_at IS NULL",
            (self._seq(pref_id),),
        ).fetchone()
        if row is None:
            raise PreferenceNotFound(pref_id)
        return _row(row)

    def list(
        self, status: PrefStatus | None = None, category: Category | None = None
    ) -> list[Preference]:
        """Oldest first."""
        rows = self._db.execute(
            "SELECT * FROM preferences WHERE deleted_at IS NULL ORDER BY seq"
        ).fetchall()
        return [
            p
            for p in map(_row, rows)
            if (status is None or p.status == status)
            and (category is None or p.category == category)
        ]

    def confirmed_recent(self, category: Category | None = None) -> list[Preference]:
        """Confirmed preferences, most recently updated first (ties: newest id first)."""
        found = self.list("confirmed", category)
        return sorted(found, key=lambda p: (p.updated_at, p.id), reverse=True)

    def update(
        self,
        pref_id: str,
        *,
        text: str | None = None,
        category: Category | None = None,
    ) -> Preference:
        current = self.get(pref_id)
        with self._db:
            self._db.execute(
                "UPDATE preferences SET text = ?, category = ?, updated_at = ? WHERE seq = ?",
                (
                    current.text if text is None else _text.validate_python(text),
                    _category.validate_python(category or current.category),
                    datetime.now(UTC).isoformat(),
                    self._seq(pref_id),
                ),
            )
        return self.get(pref_id)

    def confirm(self, pref_id: str) -> Preference:
        self.get(pref_id)
        with self._db:
            self._db.execute(
                "UPDATE preferences SET status = 'confirmed', updated_at = ? WHERE seq = ?",
                (datetime.now(UTC).isoformat(), self._seq(pref_id)),
            )
        return self.get(pref_id)

    def delete(self, pref_id: str) -> None:
        self.get(pref_id)
        with self._db:
            self._db.execute(
                "UPDATE preferences SET deleted_at = ? WHERE seq = ?",
                (datetime.now(UTC).isoformat(), self._seq(pref_id)),
            )

    def knows_text(self, text: str) -> bool:
        """True if an equal text (case/space-insensitive) is stored, removed ones included."""
        wanted = normalise(text)
        rows = self._db.execute("SELECT text FROM preferences").fetchall()
        return any(normalise(r["text"]) == wanted for r in rows)
