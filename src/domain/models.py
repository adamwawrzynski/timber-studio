"""Project-level schemas shared by the store, the API and the agent loop."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Vec3 = Annotated[list[float], Field(min_length=3, max_length=3)]


class Joint(BaseModel):
    """A semantic joint, stored on both joined parts with the same id (see add-furniture-tools design)."""

    id: str
    kind: Literal["tenon", "dovetail", "dowel", "screw"]
    role: Literal["tenon", "mortise", "hole"]
    with_part: str
    position_mm: Vec3
    axis: Literal["x", "y", "z"]
    width_mm: float = Field(gt=0)  # tenon width, or dowel/screw diameter
    thickness_mm: float | None = Field(
        default=None, gt=0
    )  # tenon only; default = width
    length_mm: float = Field(gt=0)  # total, centred on position_mm
    glue: bool = (
        False  # the joint is also glued (dowel + glue, glued tenon or dovetail)
    )


class Part(BaseModel):
    id: str
    name: str
    kind: Literal["box", "cylinder", "tapered_leg"]
    size_mm: Vec3
    position_mm: Vec3
    rotation_deg: Vec3 = [0, 0, 0]
    material: str
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    locked: bool = False  # set by the user only; the harness rejects agent mutations (AGENT-LOOP-070)
    taper_ratio: float = Field(
        default=1.0, ge=0.1, le=1.0
    )  # bottom / top section, tapered_leg only
    joints: list[Joint] = Field(default_factory=list)

    @field_validator("size_mm")
    @classmethod
    def _positive(cls, v: list[float]) -> list[float]:
        if any(x <= 0 for x in v):
            raise ValueError("size_mm must be positive")
        return v

    @model_validator(mode="after")
    def _kind_rules(self) -> "Part":
        if self.kind == "cylinder" and abs(self.size_mm[0] - self.size_mm[2]) > 1e-6:
            raise ValueError("a cylinder needs size_mm x == z (the diameter)")
        if self.taper_ratio != 1.0 and self.kind != "tapered_leg":
            raise ValueError("taper_ratio applies to tapered_leg only")
        return self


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
