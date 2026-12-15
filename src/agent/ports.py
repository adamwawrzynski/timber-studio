"""Ports the loop needs from the outside world."""

from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, field_validator

from src.domain.models import Part, Revision
from src.verify.models import Verdict


class PartNotFound(KeyError):
    def __str__(self) -> str:
        return f"unknown part {self.args[0]}"


class PartLocked(PermissionError):
    """A mutation touched a part the user locked; raised before any revision is committed."""

    def __init__(self, part_id: str) -> None:
        super().__init__(
            f"{part_id} is locked by the user; only the user can unlock it"
        )
        self.part_id = part_id


class NewPart(BaseModel):
    """A part without an id; the port allocates the id."""

    name: str
    kind: Literal["box", "cylinder", "tapered_leg"] = "box"
    size_mm: list[float] = Field(min_length=3, max_length=3)
    position_mm: list[float] = Field(min_length=3, max_length=3)
    rotation_deg: list[float] = Field(default=[0, 0, 0], min_length=3, max_length=3)
    material: str
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    taper_ratio: float = Field(default=1.0, ge=0.1, le=1.0)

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
        """Raises PartNotFound for an unknown id and PartLocked for a locked one; creates no revision then."""
        ...

    def update_part(
        self, part_id: str, changes: dict[str, Any], *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        """Like remove_part for unknown/locked ids; `changes` is validated as a Part, `id`/`locked` cannot change."""
        ...

    def update_parts(
        self, changes: dict[str, dict[str, Any]], *, run_id: str, summary: str
    ) -> tuple[list[Part], Revision]:
        """update_part for several parts at once: all are checked first, one revision is committed."""
        ...

    def add_parts(
        self, specs: list[NewPart], *, run_id: str, summary: str
    ) -> tuple[list[Part], Revision]:
        """One revision for all new parts; ids are allocated by the port."""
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
