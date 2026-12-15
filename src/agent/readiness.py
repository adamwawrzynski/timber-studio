"""The readiness gate: the agent must know enough before it plans or designs, or the user must skip the questions."""

from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints, field_validator

from src.agent.plan_tools import EXEMPT
from src.agent.questions import QuestionBroker
from src.agent.tools import Tool, ToolContext
from src.settings.autonomy import MUTATING_TOOLS

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
GATED = (MUTATING_TOOLS - EXEMPT) | {"set_plan"}


class ReadinessRequired(Exception):
    pass


class _Assess(BaseModel):
    furniture_type: Text | None = None
    overall_size_mm: list[float] | None = Field(
        default=None, min_length=3, max_length=3, description="[x, y, z] in mm"
    )
    missing: list[Text] = Field(
        default_factory=list,
        max_length=10,
        description="what else you must ask the user before designing",
    )

    @field_validator("overall_size_mm")
    @classmethod
    def _positive(cls, v: list[float] | None) -> list[float] | None:
        if v is not None and any(x <= 0 for x in v):
            raise ValueError("overall_size_mm must be positive")
        return v


class ReadinessFlow:
    def __init__(self, broker: QuestionBroker) -> None:
        self._broker = broker
        # shortcut: never pruned, one bool per run; prune with the runs if this ever grows
        self._ready: dict[str, bool] = {}

    def _assess(self, args: _Assess, ctx: ToolContext) -> dict[str, Any]:
        gaps = [
            *([] if args.furniture_type else ["furniture_type"]),
            *([] if args.overall_size_mm else ["overall_size_mm"]),
            *args.missing,
        ]
        if self._broker.is_skipped(ctx.run_id):
            self._ready[ctx.run_id] = True
            return {"ready": True, "missing": [], "assumed": gaps}
        self._ready[ctx.run_id] = not gaps
        return {"ready": not gaps, "missing": gaps}

    def tools(self) -> list[Tool]:
        return [
            Tool(
                "assess_readiness",
                "Call this first in every run, before planning or designing: say what you know (furniture_type, "
                "overall_size_mm) and list in missing anything else you must still ask the user. If it is not ready, "
                "ask about each gap with ask_user, then call it again.",
                _Assess,
                self._assess,
                phase="understand",
            )
        ]

    def guard(self, tools: list[Tool]) -> list[Tool]:
        """Planning and editing tools refuse to run until the run is ready or the user skipped the questions."""

        def wrap(tool: Tool) -> Tool:
            if tool.name not in GATED:
                return tool

            def guarded(args: Any, ctx: ToolContext) -> Any:
                if not (
                    self._ready.get(ctx.run_id) or self._broker.is_skipped(ctx.run_id)
                ):
                    raise ReadinessRequired(
                        "readiness_required: call assess_readiness first; if it reports gaps, ask the user about each "
                        "with ask_user (or let them skip), then continue."
                    )
                return tool.run(args, ctx)

            return Tool(
                tool.name, tool.description, tool.input_model, guarded, tool.phase
            )

        return [wrap(t) for t in tools]
