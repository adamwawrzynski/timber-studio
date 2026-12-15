"""Demo tools: build furniture from boxes. They act only through the ProjectState port."""

from typing import Any

from pydantic import BaseModel

from src.agent.parts_ops import find
from src.agent.ports import NewPart
from src.agent.tools import Tool, ToolContext


class _NoInput(BaseModel):
    pass


class _RemovePartInput(BaseModel):
    part_id: str


def _add_part(args: NewPart, ctx: ToolContext) -> dict[str, Any]:
    part, revision = ctx.project.add_part(
        args, run_id=ctx.run_id, summary=f"Add {args.name}"
    )
    ctx.revision, ctx.parts_changed = revision, [part.id]
    return {"part_id": part.id, "revision": revision.number}


def _remove_part(args: _RemovePartInput, ctx: ToolContext) -> dict[str, Any]:
    revision = ctx.project.remove_part(
        args.part_id, run_id=ctx.run_id, summary=f"Remove {args.part_id}"
    )
    ctx.revision, ctx.parts_changed = revision, [args.part_id]
    return {"removed": args.part_id, "revision": revision.number}


class _GetJoints(BaseModel):
    part_id: str | None = None


def _get_project_summary(args: _NoInput, ctx: ToolContext) -> dict[str, Any]:
    fields = {"id", "name", "kind", "size_mm", "position_mm", "rotation_deg", "locked"}
    parts = ctx.project.current_parts()
    return {
        "parts": [
            {**p.model_dump(include=fields), "joints": len(p.joints)} for p in parts
        ]
    }


def _get_joints(args: _GetJoints, ctx: ToolContext) -> dict[str, Any]:
    parts = ctx.project.current_parts()
    if args.part_id:
        parts = [find(parts, args.part_id)]
    return {
        "joints": [
            {"part_id": p.id, **j.model_dump(exclude_none=True)}
            for p in parts
            for j in p.joints
        ]
    }


def default_tools() -> list[Tool]:
    return [
        Tool(
            "add_part",
            "Add a box-shaped part (mm, y up, position is the box centre).",
            NewPart,
            _add_part,
        ),
        Tool("remove_part", "Remove a part by id.", _RemovePartInput, _remove_part),
        Tool(
            "get_project_summary",
            "List the parts of the current design.",
            _NoInput,
            _get_project_summary,
            phase="understand",
        ),
        Tool(
            "get_joints",
            "List joints (tenons, mortises, dowel/screw holes) with position_mm, axis, width_mm, "
            "length_mm and the joined part, for one part_id or, if omitted, every part. "
            "Each joint appears on both parts it joins, with its role there.",
            _GetJoints,
            _get_joints,
            phase="understand",
        ),
    ]
