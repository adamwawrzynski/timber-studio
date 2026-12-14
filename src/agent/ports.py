"""Ports the loop needs from the outside world."""

from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel, Field, field_validator

from src.domain.models import Part, Revision
from src.verify.models import Verdict


class PartNotFound(KeyError):
    pass


class NewPart(BaseModel):
    """A part without an id; the port allocates the id."""

    name: str
    size_mm: list[float] = Field(min_length=3, max_length=3)
    position_mm: list[float] = Field(min_length=3, max_length=3)
    rotation_deg: list[float] = Field(default=[0, 0, 0], min_length=3, max_length=3)
    material: str
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("size_mm")
    @classmethod
    def _positive(cls, v: list[float]) -> list[float]:
        if any(x <= 0 for x in v):
            raise ValueError("size_mm must be positive")
        return v


class ProjectState(Protocol):
    def current_parts(self) -> list[Part]: ...

    def current_revision(self) -> Revision | None: ...

    def add_part(
        self, spec: NewPart, *, run_id: str, summary: str
    ) -> tuple[Part, Revision]: ...

    def remove_part(self, part_id: str, *, run_id: str, summary: str) -> Revision:
        """Raises PartNotFound (and creates no revision) for an unknown id."""
        ...


@dataclass(frozen=True)
class GateOutcome:
    """What a completion gate decided: the verdict, the JSON report, and text fed back on REPAIR."""

    verdict: Verdict
    report: dict[str, Any]
    feedback: str


class CompletionGate(Protocol):
    """Harness-side check that runs when the model ends a turn (see VERIFY-010)."""

    max_repair_rounds: int

    async def check(self, project: ProjectState) -> GateOutcome: ...
