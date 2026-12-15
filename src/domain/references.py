"""Reference: a link or image the user brought. Facts (from the source) are kept apart from the agent's interpretation."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

UseFor = Literal["style", "dimensions", "material", "other"]
RefKind = Literal["url", "image"]
RefStatus = Literal["fetched", "blocked", "failed"]
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Fact(BaseModel):
    label: str
    value: str


class Interpretation(BaseModel):
    text: NonBlank
    confidence: float = Field(ge=0, le=1)


class Reference(BaseModel):
    id: str  # REF-001, per project, never reused
    kind: RefKind
    url: str | None = None
    filename: str | None = None
    media_type: str | None = None
    use_for: UseFor
    status: RefStatus
    blocked_reason: str | None = None
    untrusted: Literal[True] = True  # fetched or uploaded content is never trusted
    facts: list[Fact] = Field(default_factory=list)  # written by the harness only
    interpretation: Interpretation | None = None  # written by the agent tool only
    created_at: datetime
