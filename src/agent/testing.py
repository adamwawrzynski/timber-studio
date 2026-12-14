"""Test doubles: an in-memory ProjectState and an event recorder."""

from datetime import UTC, datetime
from typing import Any

from src.agent.ports import NewPart, PartNotFound
from src.domain.events import EVENT_PAYLOADS
from src.domain.models import Part, Revision


class InMemoryProjectState:
    def __init__(self) -> None:
        self.parts: list[Part] = []
        self.revisions: list[Revision] = []
        self._next_part = 1

    def current_parts(self) -> list[Part]:
        return list(self.parts)

    def current_revision(self) -> Revision | None:
        return self.revisions[-1] if self.revisions else None

    def _commit(self, run_id: str, summary: str) -> Revision:
        number = len(self.revisions) + 1
        rev = Revision(
            id=f"rev-{number}",
            number=number,
            run_id=run_id,
            summary=summary,
            parts=list(self.parts),
            created_at=datetime.now(UTC),
        )
        self.revisions.append(rev)
        return rev

    def add_part(
        self, spec: NewPart, *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        part = Part(id=f"P-{self._next_part:03d}", kind="box", **spec.model_dump())
        self._next_part += 1
        self.parts.append(part)
        return part, self._commit(run_id, summary)

    def remove_part(self, part_id: str, *, run_id: str, summary: str) -> Revision:
        if not any(p.id == part_id for p in self.parts):
            raise PartNotFound(part_id)
        self.parts = [p for p in self.parts if p.id != part_id]
        return self._commit(run_id, summary)


class EventRecorder:
    """Callable `emit` that records (type, payload) pairs and validates them against the event schemas."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, event_type: str, payload: dict[str, Any]) -> None:
        EVENT_PAYLOADS[event_type].model_validate(payload)  # raises on schema drift
        self.events.append((event_type, payload))

    @property
    def types(self) -> list[str]:
        return [t for t, _ in self.events]
