"""ProjectState port over the backend's per-run ProjectHandle (structural; no import from src/api)."""

from typing import Protocol

from src.agent.ports import NewPart, PartNotFound
from src.domain.models import Part, Revision


class ProjectHandle(Protocol):
    def current_revision(self) -> Revision | None: ...

    def allocate_part_id(self) -> str: ...

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision: ...


class HandleProjectState:
    def __init__(self, handle: ProjectHandle) -> None:
        self._handle = handle

    def current_parts(self) -> list[Part]:
        revision = self._handle.current_revision()
        return list(revision.parts) if revision else []

    def current_revision(self) -> Revision | None:
        return self._handle.current_revision()

    def add_part(
        self, spec: NewPart, *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        parts = self.current_parts()
        part = Part(id=self._handle.allocate_part_id(), kind="box", **spec.model_dump())
        return part, self._handle.commit_revision(summary, [*parts, part])

    def remove_part(self, part_id: str, *, run_id: str, summary: str) -> Revision:
        parts = self.current_parts()
        if not any(p.id == part_id for p in parts):
            raise PartNotFound(part_id)
        return self._handle.commit_revision(
            summary, [p for p in parts if p.id != part_id]
        )
