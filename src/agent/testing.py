"""Test doubles: an in-memory ProjectState and an event recorder."""

from datetime import UTC, datetime
from typing import Any

from src.agent.parts_ops import PartMutations
from src.domain.events import EVENT_PAYLOADS
from src.domain.models import Part, Revision


class InMemoryProjectState(PartMutations):
    def __init__(self) -> None:
        self.parts: list[Part] = []
        self.revisions: list[Revision] = []
        self._next_part = 1

    def current_parts(self) -> list[Part]:
        return list(self.parts)

    def current_revision(self) -> Revision | None:
        return self.revisions[-1] if self.revisions else None

    def _new_part_id(self) -> str:
        part_id = f"P-{self._next_part:03d}"
        self._next_part += 1
        return part_id

    def _commit(
        self, run_id: str, summary: str, parts: list[Part] | None = None
    ) -> Revision:
        if parts is not None:
            self.parts = list(parts)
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
