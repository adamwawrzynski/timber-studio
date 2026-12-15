"""Agent tools for requirements. They act on the run's project and never create revisions."""

from typing import Any

from pydantic import BaseModel

from src.agent.tools import Tool, ToolContext
from src.domain.requirements import (
    Priority,
    RequirementText,
    Source,
    with_change_flags,
)
from src.store.sqlite import Store


class _NoInput(BaseModel):
    pass


class _AddInput(BaseModel):
    text: RequirementText
    priority: Priority = "should"
    source: Source = "inferred"


class _UpdateInput(BaseModel):
    id: str
    text: RequirementText | None = None
    priority: Priority | None = None


def requirement_tools(store: Store) -> list[Tool]:
    def project_id(ctx: ToolContext) -> str:
        run = store.get_run(ctx.run_id)
        if run is None:
            raise LookupError("unknown run")
        return run.project_id

    def add(args: _AddInput, ctx: ToolContext) -> dict[str, Any]:
        req = store.requirements.create(
            project_id(ctx), args.text, args.priority, args.source
        )
        return {"id": req.id, "status": req.status}

    def update(args: _UpdateInput, ctx: ToolContext) -> dict[str, Any]:
        req = store.requirements.update(
            project_id(ctx), args.id, text=args.text, priority=args.priority
        )
        return {"id": req.id, "status": req.status}

    def get(args: _NoInput, ctx: ToolContext) -> dict[str, Any]:
        pid = project_id(ctx)
        revision = store.current_revision(pid)
        views = with_change_flags(
            store.requirements.list(pid), revision.created_at if revision else None
        )
        return {
            "requirements": [
                {
                    "id": v.id,
                    "text": v.text,
                    "priority": v.priority,
                    "source": v.source,
                    "status": v.status,
                    "changed_since_revision": v.changed_since_revision,
                }
                for v in views
            ]
        }

    return [
        Tool(
            "add_requirement",
            "Record a requirement (a constraint or wish the design must meet). Use source 'inferred' for what you "
            "assume (the user must confirm it), 'user' only for what the user said, 'reference' for facts from a reference.",
            _AddInput,
            add,
        ),
        Tool(
            "update_requirement",
            "Change the text or priority of a requirement. Status and source are not changeable by you.",
            _UpdateInput,
            update,
        ),
        Tool(
            "get_requirements",
            "List the project's requirements; changed_since_revision marks ones edited after the current revision.",
            _NoInput,
            get,
        ),
    ]
