"""SQLite persistence for references. Raw content lives in its own columns and never in the listed entity."""

import json
import sqlite3
import uuid
from datetime import UTC, datetime

from src.domain.references import (
    Fact,
    Interpretation,
    RefKind,
    RefStatus,
    Reference,
    UseFor,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS refs(
    project_id TEXT NOT NULL, seq INTEGER NOT NULL, kind TEXT NOT NULL, url TEXT, filename TEXT,
    media_type TEXT, use_for TEXT NOT NULL, status TEXT NOT NULL, blocked_reason TEXT,
    facts_json TEXT NOT NULL, interpretation_json TEXT, content_text TEXT, content_bytes BLOB,
    image_token TEXT, created_at TEXT NOT NULL, deleted_at TEXT, PRIMARY KEY(project_id, seq));
"""


class ReferenceNotFound(KeyError):
    pass


def _row(r: sqlite3.Row) -> Reference:
    return Reference(
        id=f"REF-{r['seq']:03d}",
        kind=r["kind"],
        url=r["url"],
        filename=r["filename"],
        media_type=r["media_type"],
        use_for=r["use_for"],
        status=r["status"],
        blocked_reason=r["blocked_reason"],
        facts=json.loads(r["facts_json"]),
        interpretation=json.loads(r["interpretation_json"])
        if r["interpretation_json"]
        else None,
        created_at=r["created_at"],
    )


class ReferenceStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.executescript(SCHEMA)

    def _seq(self, ref_id: str) -> int:
        try:
            return int(ref_id.removeprefix("REF-"))
        except ValueError:
            raise ReferenceNotFound(ref_id) from None

    def create(
        self,
        project_id: str,
        *,
        kind: RefKind,
        use_for: UseFor,
        status: RefStatus,
        url: str | None = None,
        filename: str | None = None,
        media_type: str | None = None,
        blocked_reason: str | None = None,
        facts: list[Fact] | None = None,
        content_text: str | None = None,
        content_bytes: bytes | None = None,
    ) -> Reference:
        token = uuid.uuid4().hex if content_bytes is not None else None
        with self._db:
            (seq,) = (
                self._db.execute(  # deleted rows count, so a number is never reused
                    "SELECT COALESCE(MAX(seq), 0) + 1 FROM refs WHERE project_id = ?",
                    (project_id,),
                ).fetchone()
            )
            self._db.execute(
                "INSERT INTO refs VALUES (?,?,?,?,?,?,?,?,?,?,NULL,?,?,?,?,NULL)",
                (
                    project_id,
                    seq,
                    kind,
                    url,
                    filename,
                    media_type,
                    use_for,
                    status,
                    blocked_reason,
                    json.dumps([f.model_dump() for f in facts or []]),
                    content_text,
                    content_bytes,
                    token,
                    datetime.now(UTC).isoformat(),
                ),
            )
        return self.get(project_id, f"REF-{seq:03d}")

    def _live(self, project_id: str, ref_id: str) -> sqlite3.Row:
        row = self._db.execute(
            "SELECT * FROM refs WHERE project_id = ? AND seq = ? AND deleted_at IS NULL",
            (project_id, self._seq(ref_id)),
        ).fetchone()
        if row is None:
            raise ReferenceNotFound(ref_id)
        return row

    def get(self, project_id: str, ref_id: str) -> Reference:
        return _row(self._live(project_id, ref_id))

    def list(self, project_id: str) -> list[Reference]:
        rows = self._db.execute(
            "SELECT * FROM refs WHERE project_id = ? AND deleted_at IS NULL ORDER BY seq",
            (project_id,),
        ).fetchall()
        return [_row(r) for r in rows]

    def delete(self, project_id: str, ref_id: str) -> None:
        self._live(project_id, ref_id)
        with self._db:
            self._db.execute(
                "UPDATE refs SET deleted_at = ?, content_text = NULL, content_bytes = NULL, image_token = NULL"
                " WHERE project_id = ? AND seq = ?",
                (datetime.now(UTC).isoformat(), project_id, self._seq(ref_id)),
            )

    def set_interpretation(
        self, project_id: str, ref_id: str, text: str, confidence: float
    ) -> Reference:
        self._live(project_id, ref_id)
        value = Interpretation(
            text=text, confidence=confidence
        )  # validates before anything is written
        with self._db:
            self._db.execute(
                "UPDATE refs SET interpretation_json = ? WHERE project_id = ? AND seq = ?",
                (value.model_dump_json(), project_id, self._seq(ref_id)),
            )
        return self.get(project_id, ref_id)

    def content(
        self, project_id: str, ref_id: str
    ) -> tuple[str | None, bytes | None, str | None]:
        """(text, image bytes, media type) of a reference."""
        row = self._live(project_id, ref_id)
        return row["content_text"], row["content_bytes"], row["media_type"]

    def image_token(self, project_id: str, ref_id: str) -> str | None:
        return self._live(project_id, ref_id)["image_token"]

    def image_by_token(self, token: str) -> tuple[str, bytes] | None:
        row = self._db.execute(
            "SELECT media_type, content_bytes FROM refs WHERE image_token = ? AND deleted_at IS NULL",
            (token,),
        ).fetchone()
        return (row["media_type"], row["content_bytes"]) if row else None
