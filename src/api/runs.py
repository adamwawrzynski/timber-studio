"""Types shared by the run manager (backend) and the agent runner (see add-backend-api design.md)."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from src.domain.events import AgentEvent
from src.domain.models import Part, Revision


@dataclass
class Settings:
    """The live settings object: shared (not copied) by the manager and the routes, mutated by /api/settings."""

    provider: Literal["scripted", "anthropic", "openai"] = "scripted"
    model: str = "scripted"
    api_key: str | None = field(
        default=None, repr=False
    )  # construction input: the environment key of `provider`
    max_iterations: int = 8
    max_tool_calls: int = (
        40  # a fully fastened design needs about one add_joint call per touching pair
    )
    max_context_turns: int = 8
    max_context_tokens: int = 60_000
    autonomy: Literal["agentic", "ask"] = "agentic"
    detail_level: Literal["basic", "advanced", "developer"] = "basic"
    live_agent: bool = True
    byok: bool = True
    custom_code: bool = False
    env_keys: dict[str, str] = field(default_factory=dict, repr=False)
    memory_keys: dict[str, str] = field(
        default_factory=dict, repr=False
    )  # set through the API, never persisted
    key_state: dict[str, str] = field(
        default_factory=dict
    )  # "invalid" | "verified" per provider

    def __post_init__(self) -> None:
        if self.api_key and self.provider != "scripted":
            self.env_keys.setdefault(self.provider, self.api_key)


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
