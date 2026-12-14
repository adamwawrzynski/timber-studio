"""Project-level schemas shared by the store, the API and the agent loop."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

Vec3 = Annotated[list[float], Field(min_length=3, max_length=3)]


class Part(BaseModel):
    id: str
    name: str
    kind: Literal["box"]
    size_mm: Vec3
    position_mm: Vec3
    rotation_deg: Vec3 = [0, 0, 0]
    material: str
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("size_mm")
    @classmethod
    def _positive(cls, v: list[float]) -> list[float]:
        if any(x <= 0 for x in v):
            raise ValueError("size_mm must be positive")
        return v


class RevisionSummary(BaseModel):
    id: str
    number: int
    run_id: str | None
    summary: str
    parts_count: int
    created_at: datetime


class Revision(BaseModel):
    id: str
    number: int
    run_id: str | None
    summary: str
    parts: list[Part]
    created_at: datetime


class Project(BaseModel):
    id: str
    name: str
    created_at: datetime


class Message(BaseModel):
    id: str
    project_id: str
    role: Literal["user", "assistant"]
    text: str
    run_id: str | None
    created_at: datetime
