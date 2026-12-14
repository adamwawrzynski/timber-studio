"""Types shared by the run manager (backend) and the agent runner (see add-backend-api design.md)."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from src.domain.events import AgentEvent
from src.domain.models import Part, Revision


@dataclass(frozen=True)
class Settings:
    provider: Literal["scripted", "anthropic", "openai"] = "scripted"
    model: str = "scripted"
    api_key: str | None = None


class ProjectHandle(Protocol):
    """Store operations bound to one project and one run."""

    def current_revision(self) -> Revision | None: ...

    def allocate_part_id(self) -> str: ...

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision: ...


@dataclass
class RunContext:
    run_id: str
    project_id: str
    user_message: str
    emit: Callable[[str, dict[str, Any]], AgentEvent]
    cancelled: Callable[[], bool]
    project: ProjectHandle


AgentRunner = Callable[[RunContext], Awaitable[None]]
