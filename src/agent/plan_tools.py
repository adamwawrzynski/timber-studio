"""The planning step: a persistent project plan the harness makes the agent consult before editing and finish before stopping."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.agent.tools import Tool, ToolContext
from src.settings.autonomy import MUTATING_TOOLS
from src.store.sqlite import Store

Status = Literal["pending", "doing", "done", "dropped"]
# Recording requirements or reference conclusions may come first: they are what the plan is made from.
_EXEMPT = {"add_requirement", "update_requirement", "set_reference_interpretation"}


class PlanRequired(Exception):
    pass


class _Step(BaseModel):
    text: str = Field(min_length=1)
    status: Status = "pending"


class _SetPlan(BaseModel):
    steps: list[_Step] = Field(min_length=1, max_length=15)


class _MarkStep(BaseModel):
    step: int = Field(ge=1, description="1-based step number from get_plan")
    status: Status


class _NoInput(BaseModel):
    pass


class PlanFlow:
    def __init__(self, store: Store) -> None:
        self._store = store
        self._seen: set[str] = set()  # runs that have read or written the plan

    def _project(self, ctx: ToolContext) -> str:
        run = self._store.get_run(ctx.run_id)
        if run is None:
            raise LookupError("unknown run")
        return run.project_id

    def _view(self, ctx: ToolContext) -> dict[str, Any]:
        self._seen.add(ctx.run_id)
        steps = self._store.plans.get(self._project(ctx)) or []
        return {"plan": [{"step": i, **s} for i, s in enumerate(steps, 1)]}

    def _set(self, args: _SetPlan, ctx: ToolContext) -> dict[str, Any]:
        self._store.plans.save(self._project(ctx), [s.model_dump() for s in args.steps])
        return self._view(ctx)

    def _mark(self, args: _MarkStep, ctx: ToolContext) -> dict[str, Any]:
        project_id = self._project(ctx)
        steps = self._store.plans.get(project_id) or []
        if args.step > len(steps):
            raise ValueError(f"the plan has {len(steps)} steps")
        steps[args.step - 1]["status"] = args.status
        self._store.plans.save(project_id, steps)
        return self._view(ctx)

    def tools(self) -> list[Tool]:
        return [
            Tool(
                "get_plan",
                "Read the project's plan (numbered steps with status pending/doing/done/dropped). "
                "Call it first in every run.",
                _NoInput,
                lambda a, ctx: self._view(ctx),
                phase="plan",
            ),
            Tool(
                "set_plan",
                "Create or replace the plan: a short ordered list of concrete steps. Do this when there is no plan or "
                "the user's new message changes it; keep finished steps as done.",
                _SetPlan,
                self._set,
                phase="plan",
            ),
            Tool(
                "update_plan_step",
                "Set the status of one plan step: doing when you start it, done when finished, dropped when it no "
                "longer applies.",
                _MarkStep,
                self._mark,
                phase="plan",
            ),
        ]

    def guard(self, tools: list[Tool]) -> list[Tool]:
        """Part-editing tools refuse to run until this run has read the plan and a plan exists."""

        def wrap(tool: Tool) -> Tool:
            if tool.name not in MUTATING_TOOLS - _EXEMPT:
                return tool

            def guarded(args: Any, ctx: ToolContext) -> Any:
                if ctx.run_id not in self._seen or not self._store.plans.get(
                    self._project(ctx)
                ):
                    raise PlanRequired(
                        "plan_required: call get_plan first; if there is no plan, or the user's message changes it, "
                        "call set_plan, then continue with the plan."
                    )
                return tool.run(args, ctx)

            return Tool(
                tool.name, tool.description, tool.input_model, guarded, tool.phase
            )

        return [wrap(t) for t in tools]

    def open_steps(self, run_id: str, project_id: str) -> str | None:
        """Feedback listing unfinished steps, or None when the run never used the plan or nothing is open."""
        if run_id not in self._seen:
            return None
        open_ = [
            f"{i}. {s['text']} ({s['status']})"
            for i, s in enumerate(self._store.plans.get(project_id) or [], 1)
            if s["status"] in ("pending", "doing")
        ]
        if not open_:
            return None
        return (
            "The plan still has unfinished steps:\n"
            + "\n".join(open_)
            + "\nCarry them out, or change the plan with set_plan / update_plan_step (done or dropped), then continue."
        )
