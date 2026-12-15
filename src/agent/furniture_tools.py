"""Furniture edit tools. They act only through the ProjectState port, so part locks always apply."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from src.agent.parts_ops import find
from src.agent.ports import NewPart
from src.agent.tools import Tool, ToolContext
from src.domain.models import Joint, Vec3


class _PartId(BaseModel):
    part_id: str


class _Move(_PartId):
    position_mm: Vec3 | None = None
    delta_mm: Vec3 | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "_Move":
        if (self.position_mm is None) == (self.delta_mm is None):
            raise ValueError("give exactly one of position_mm and delta_mm")
        return self


class _Resize(_PartId):
    size_mm: Vec3

    @field_validator("size_mm")
    @classmethod
    def _positive(cls, v: list[float]) -> list[float]:
        if any(x <= 0 for x in v):
            raise ValueError("size_mm must be positive")
        return v


class _Rename(_PartId):
    name: str = Field(min_length=1)


class _Material(_PartId):
    material: str
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class _Update(_PartId):
    name: str | None = Field(default=None, min_length=1)
    kind: Literal["box", "cylinder", "tapered_leg"] | None = None
    size_mm: Vec3 | None = None
    position_mm: Vec3 | None = None
    rotation_deg: Vec3 | None = None
    material: str | None = None
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    taper_ratio: float | None = Field(default=None, ge=0.1, le=1.0)

    @model_validator(mode="after")
    def _something(self) -> "_Update":
        if not self.model_dump(exclude={"part_id"}, exclude_none=True):
            raise ValueError("give at least one field to change")
        return self


class _Duplicate(_PartId):
    count: int = Field(ge=1, le=20)
    offset_mm: Vec3


class _AddJoint(_PartId):
    with_part: str
    kind: Literal["tenon", "dowel", "screw"]
    position_mm: Vec3
    axis: Literal["x", "y", "z"]
    width_mm: float = Field(gt=0)
    length_mm: float = Field(gt=0)
    thickness_mm: float | None = Field(default=None, gt=0)
    with_dowel: bool = False  # dowel only: also add the physical dowel as a part


# a cylinder stands along y; this rotates it to lie along the joint axis
_LIE_ALONG = {"x": [0, 0, 90], "y": [0, 0, 0], "z": [90, 0, 0]}


def _done(
    ctx: ToolContext, changed: list[str], revision: Any, **out: Any
) -> dict[str, Any]:
    ctx.revision, ctx.parts_changed = revision, changed
    return {**out, "revision": revision.number}


def _edit(
    ctx: ToolContext, part_id: str, changes: dict[str, Any], summary: str
) -> dict[str, Any]:
    _, revision = ctx.project.update_part(
        part_id, changes, run_id=ctx.run_id, summary=summary
    )
    return _done(ctx, [part_id], revision, part_id=part_id, **changes)


def _move(args: _Move, ctx: ToolContext) -> dict[str, Any]:
    position = args.position_mm
    if position is None:
        assert args.delta_mm is not None
        current = find(ctx.project.current_parts(), args.part_id).position_mm
        position = [c + d for c, d in zip(current, args.delta_mm, strict=True)]
    return _edit(ctx, args.part_id, {"position_mm": position}, f"Move {args.part_id}")


def _resize(args: _Resize, ctx: ToolContext) -> dict[str, Any]:
    return _edit(ctx, args.part_id, {"size_mm": args.size_mm}, f"Resize {args.part_id}")


def _rename(args: _Rename, ctx: ToolContext) -> dict[str, Any]:
    return _edit(ctx, args.part_id, {"name": args.name}, f"Rename {args.part_id}")


def _set_material(args: _Material, ctx: ToolContext) -> dict[str, Any]:
    changes = {"material": args.material} | (
        {"color": args.color} if args.color else {}
    )
    return _edit(ctx, args.part_id, changes, f"Set material of {args.part_id}")


def _update(args: _Update, ctx: ToolContext) -> dict[str, Any]:
    changes = args.model_dump(exclude={"part_id"}, exclude_none=True)
    return _edit(ctx, args.part_id, changes, f"Update {args.part_id}")


def _duplicate(args: _Duplicate, ctx: ToolContext) -> dict[str, Any]:
    source = find(ctx.project.current_parts(), args.part_id)
    specs = [
        NewPart(
            name=f"{source.name} {i + 1}",
            kind=source.kind,
            size_mm=source.size_mm,
            position_mm=[
                p + i * o
                for p, o in zip(source.position_mm, args.offset_mm, strict=True)
            ],
            rotation_deg=source.rotation_deg,
            material=source.material,
            color=source.color,
            taper_ratio=source.taper_ratio,
        )
        for i in range(1, args.count + 1)
    ]
    new, revision = ctx.project.add_parts(
        specs, run_id=ctx.run_id, summary=f"Duplicate {args.part_id} x{args.count}"
    )
    return _done(ctx, [p.id for p in new], revision, part_ids=[p.id for p in new])


def _add_joint(args: _AddJoint, ctx: ToolContext) -> dict[str, Any]:
    if args.part_id == args.with_part:
        raise ValueError("a joint needs two different parts")
    parts = ctx.project.current_parts()
    a, b = find(parts, args.part_id), find(parts, args.with_part)
    taken = [int(j.id[2:]) for p in parts for j in p.joints if j.id[2:].isdigit()]
    joint_id = f"J-{max(taken, default=0) + 1:03d}"
    roles = ("tenon", "mortise") if args.kind == "tenon" else ("hole", "hole")
    if args.with_dowel and args.kind != "dowel":
        raise ValueError("with_dowel only applies to kind dowel")
    shared = args.model_dump(exclude={"part_id", "with_part", "with_dowel"})
    side_a = Joint(id=joint_id, role=roles[0], with_part=b.id, **shared)
    side_b = Joint(id=joint_id, role=roles[1], with_part=a.id, **shared)
    _, revision = ctx.project.update_parts(
        {
            a.id: {"joints": [*a.joints, side_a]},
            b.id: {"joints": [*b.joints, side_b]},
        },
        run_id=ctx.run_id,
        summary=f"Join {a.id} and {b.id} ({args.kind})",
    )
    if not args.with_dowel:
        return _done(ctx, [a.id, b.id], revision, joint_id=joint_id)
    # shortcut: two revisions (joint, then dowel part); the joint-only state is itself valid
    (dowel,), revision = ctx.project.add_parts(
        [
            NewPart(
                name=f"Dowel {joint_id}",
                kind="cylinder",
                size_mm=[args.width_mm, args.length_mm, args.width_mm],
                position_mm=args.position_mm,
                rotation_deg=_LIE_ALONG[args.axis],
                material="beech",
                color="#d9c29a",
            )
        ],
        run_id=ctx.run_id,
        summary=f"Dowel for {joint_id}",
    )
    return _done(
        ctx, [a.id, b.id, dowel.id], revision, joint_id=joint_id, dowel_part_id=dowel.id
    )


def furniture_tools() -> list[Tool]:
    return [
        Tool(
            "move_part",
            "Move a part: give position_mm (the new centre) or delta_mm (offset), exactly one.",
            _Move,
            _move,
        ),
        Tool(
            "resize_part", "Set a part's size_mm; its centre stays.", _Resize, _resize
        ),
        Tool("rename_part", "Rename a part.", _Rename, _rename),
        Tool(
            "set_material",
            "Set a part's material and optionally its #rrggbb colour.",
            _Material,
            _set_material,
        ),
        Tool(
            "update_part",
            "Change any fields of an existing part in one call (name, kind, size_mm, position_mm, "
            "rotation_deg, material, color, taper_ratio); omitted fields stay. Use it instead of "
            "remove_part + add_part: the id, joints and lock are kept.",
            _Update,
            _update,
        ),
        Tool(
            "duplicate_part",
            "Make count copies of a part in a pattern: copy i is at position + i * offset_mm.",
            _Duplicate,
            _duplicate,
        ),
        Tool(
            "add_joint",
            "Join two touching parts with a tenon (tenon on part_id, mortise in with_part), dowel or screw "
            "(bored through both). position_mm is the joint centre on the contact plane, axis the "
            "direction it runs, length_mm its total length (half in each part), width_mm the tenon "
            "width or the dowel/screw diameter. with_dowel=true (dowel only) also adds the dowel itself as a "
            "cylinder part filling the two holes.",
            _AddJoint,
            _add_joint,
        ),
    ]
