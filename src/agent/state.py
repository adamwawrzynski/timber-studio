"""ProjectState port over the backend's per-run ProjectHandle (structural; no import from src/api)."""

from typing import Protocol

from src.agent.parts_ops import PartMutations
from src.domain.models import Part, Revision


class ProjectHandle(Protocol):
    def current_revision(self) -> Revision | None: ...

    def allocate_part_id(self) -> str: ...

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision: ...


class HandleProjectState(PartMutations):
    def __init__(self, handle: ProjectHandle) -> None:
        self._handle = handle

    def current_parts(self) -> list[Part]:
        revision = self._handle.current_revision()
        return list(revision.parts) if revision else []

    def current_revision(self) -> Revision | None:
        return self._handle.current_revision()

    def _commit(self, run_id: str, summary: str, parts: list[Part]) -> Revision:
        return self._handle.commit_revision(summary, parts)

    def _new_part_id(self) -> str:
        return self._handle.allocate_part_id()
