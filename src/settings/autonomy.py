"""Autonomy "ask before changes", enforced by the harness (SETTINGS-005), not by the prompt."""

from typing import Any

from src.agent.tools import Tool, ToolContext
from src.api.runs import Settings
from src.store.sqlite import Store

# Tools that change project state. Add a name here when a new mutating tool is registered.
MUTATING_TOOLS: set[str] = {
    "add_part",
    "remove_part",
    "move_part",
    "resize_part",
    "rename_part",
    "set_material",
    "update_part",
    "duplicate_part",
    "add_joint",
    "add_requirement",
    "update_requirement",
    "set_reference_interpretation",
}


class ApprovalRequired(Exception):
    pass


def guard_tools(tools: list[Tool], store: Store, settings: Settings) -> list[Tool]:
    def wrap(tool: Tool) -> Tool:
        if tool.name not in MUTATING_TOOLS:
            return tool

        async def guarded(args: Any, ctx: ToolContext) -> dict[str, Any]:
            if settings.autonomy == "ask":
                run = store.get_run(ctx.run_id)
                if run is None or not store.app_settings.approved_for_run(
                    run.project_id, ctx.run_id
                ):
                    raise ApprovalRequired(
                        "approval_required: the user chose 'Ask before changes'. Describe the change you want to make "
                        "and wait for the user to approve it."
                    )
            result = tool.run(args, ctx)
            return await result if hasattr(result, "__await__") else result  # type: ignore[misc]

        return Tool(tool.name, tool.description, tool.input_model, guarded)

    return [wrap(t) for t in tools]
