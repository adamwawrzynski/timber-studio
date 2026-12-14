"""Tool registry: typed pydantic inputs, JSON schema derived from the same model."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from src.agent.ports import ProjectState
from src.agent.types import ToolSpec
from src.domain.models import Revision


@dataclass
class ToolContext:
    project: ProjectState
    run_id: str
    # Set by mutating tools; the loop turns it into `revision.created` after `step.finished`.
    revision: Revision | None = None
    parts_changed: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    run: Callable[[Any, ToolContext], dict[str, Any] | Awaitable[dict[str, Any]]]

    def spec(self) -> ToolSpec:
        return ToolSpec(
            self.name, self.description, self.input_model.model_json_schema()
        )
