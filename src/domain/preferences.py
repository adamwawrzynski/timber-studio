"""Preference: a user-level (cross-project) memory entity, see openspec/specs/preferences."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

Category = Literal[
    "style", "materials", "tools", "experience", "budget", "communication", "other"
]
PrefSource = Literal["user", "inferred"]
PrefStatus = Literal["confirmed", "proposed"]
PreferenceText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Evidence(BaseModel):
    project_id: str
    message_id: str


class Preference(BaseModel):
    id: str  # PREF-001, global, never reused
    text: PreferenceText
    category: Category
    source: PrefSource
    status: PrefStatus
    evidence: Evidence | None
    created_at: datetime
    updated_at: datetime


def initial_status(source: PrefSource) -> PrefStatus:
    return "confirmed" if source == "user" else "proposed"


def normalise(text: str) -> str:
    return " ".join(text.casefold().split())
