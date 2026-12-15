"""Requirement: a persistent project entity (see docs/design/event-contract.md, "Requirements")."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

Priority = Literal["must", "should", "could"]
Source = Literal["user", "inferred", "reference"]
Status = Literal["confirmed", "proposed"]
RequirementText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Requirement(BaseModel):
    id: str  # REQ-001, per project, never reused
    text: RequirementText
    priority: Priority
    source: Source
    status: Status
    created_at: datetime
    updated_at: (
        datetime  # bumped by a text/priority edit only (confirming does not count)
    )


def initial_status(source: Source) -> Status:
    return "confirmed" if source == "user" else "proposed"


class RequirementView(Requirement):
    """A requirement as served to the web and to the agent."""

    changed_since_revision: bool = False


def with_change_flags(
    requirements: list[Requirement], revision_created_at: datetime | None
) -> list[RequirementView]:
    """Flag the requirements edited after the current revision (False when there is no revision)."""
    return [
        RequirementView(
            **r.model_dump(),
            changed_since_revision=revision_created_at is not None
            and r.updated_at > revision_created_at,
        )
        for r in requirements
    ]
