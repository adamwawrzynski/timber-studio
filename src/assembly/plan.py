"""Assembly plan: a deterministic order of parts, each slid into place along one world axis (ASSEMBLY-001..004).

Derived from a revision's parts on every request, never stored. Imports only the domain and the kernel port.
"""

import math
from typing import Literal

from pydantic import BaseModel

from src.domain.models import Joint, Part
from src.geometry.kernel import BuiltModel, GeometryError

AXES = "xyz"
# (axis index, sign of the motion) tried for a part with no joint to a placed part: lowered from above first.
FALLBACK = ((1, -1), (0, 1), (0, -1), (2, 1), (2, -1), (1, 1))
MAX_SAMPLES = 200
CONTACT_MM = (
    1.0  # also sampled: just off the final pose, where a part meets its neighbours
)
TOLERANCE_MM3 = 1.0
TOOL_ORDER = ("drill", "screwdriver", "mallet", "glue", "clamp")


class Step(BaseModel):
    index: int
    part_id: str
    direction: list[float] | None = None  # unit vector of the part's motion into place
    travel_mm: float | None = None
    status: Literal["clear", "blocked", "inconclusive"]
    reason: str | None = None
    blocked_by: str | None = None
    samples: int | None = None
    joint_ids: list[str] = []
    tools: list[str] = []


def _volume(p: Part) -> float:
    return p.size_mm[0] * p.size_mm[1] * p.size_mm[2]


def _links(part: Part, placed: list[Part]) -> list[tuple[Joint, Part]]:
    """Joints between `part` and the placed parts, from either side (a joint may be stored on one part only)."""
    by_id = {q.id: q for q in placed}
    found = {j.id: (j, by_id[j.with_part]) for j in part.joints if j.with_part in by_id}
    for q in placed:
        for j in q.joints:
            if j.with_part == part.id and j.id not in found:
                found[j.id] = (j, q)
    return sorted(found.values(), key=lambda link: link[0].id)


def _tools(joints: list[Joint]) -> list[str]:
    wanted = set()
    for j in joints:
        if j.kind in ("dowel", "screw"):
            wanted.add("drill")
        if j.kind == "screw":
            wanted.add("screwdriver")
        if j.kind in ("tenon", "dovetail"):
            wanted.add("mallet")
        if j.glue:
            wanted |= {"glue", "clamp"}
    return [t for t in TOOL_ORDER if t in wanted]


def _extent_mm(parts: list[Part], axis: int) -> float:
    """A bound on the model's size along an axis: every part at its half-diagonal, so rotation cannot exceed it."""
    reach = [
        (p.position_mm[axis], math.sqrt(sum(s * s for s in p.size_mm)) / 2)
        for p in parts
    ]
    return max(c + r for c, r in reach) - min(c - r for c, r in reach)


def _vector(axis: int, sign: int) -> list[float]:
    return [float(sign if i == axis else 0) for i in range(3)]


def _joint_direction(
    part: Part, links: list[tuple[Joint, Part]]
) -> tuple[int, int] | str:
    """The (axis, sign) of the slide the joints demand, or the reason there is none."""
    wanted = set()
    for joint, partner in links:
        if joint.kind == "dovetail":
            return "unsupported_joint"
        i = AXES.index(joint.axis)
        gap = part.position_mm[i] - partner.position_mm[i]
        if abs(gap) < 1e-6:
            return "no_direction"
        wanted.add(
            (i, -1 if gap > 0 else 1)
        )  # a part beyond its partner moves back toward it
    return wanted.pop() if len(wanted) == 1 else "conflicting_directions"


def _distances(part: Part, travel: float) -> list[float]:
    """Steps no longer than half the part's thinnest side, so a plate cannot hop over a plate of any thickness."""
    n = min(MAX_SAMPLES, math.ceil(travel / (min(part.size_mm) / 2)))
    return [CONTACT_MM, *(travel * i / n for i in range(1, n + 1))]


def _sweep(
    model: BuiltModel,
    part: Part,
    placed: list[Part],
    axis: int,
    sign: int,
    travel: float,
):
    distances = _distances(part, travel)
    retreat = tuple(-c for c in _vector(axis, sign))
    blocker = model.sweep_blocker(
        part.id, [q.id for q in placed], retreat, distances, TOLERANCE_MM3
    )
    return blocker, len(distances)


def _step(
    index: int,
    part: Part,
    placed: list[Part],
    everyone: list[Part],
    model: BuiltModel | None,
) -> Step:
    links = _links(part, placed)
    joints = [j for j, _ in links]
    base = {
        "index": index,
        "part_id": part.id,
        "joint_ids": [j.id for j in joints],
        "tools": _tools(joints),
    }
    choice = _joint_direction(part, links) if links else None
    if isinstance(choice, str):
        return Step(**base, status="inconclusive", reason=choice)
    candidates = [choice] if choice else list(FALLBACK)
    if model is None:
        axis, sign = candidates[0]
        return Step(
            **base,
            direction=_vector(axis, sign),
            travel_mm=_extent_mm(everyone, axis),
            status="inconclusive",
            reason="kernel_unavailable",
        )
    first: Step | None = None
    for axis, sign in candidates:
        travel = _extent_mm(everyone, axis)
        try:
            blocker, samples = _sweep(model, part, placed, axis, sign, travel)
        except GeometryError:
            return Step(
                **base,
                direction=_vector(axis, sign),
                travel_mm=travel,
                status="inconclusive",
                reason="kernel_unavailable",
            )
        if blocker is None:
            return Step(
                **base,
                direction=_vector(axis, sign),
                travel_mm=travel,
                status="clear",
                samples=samples,
            )
        first = first or Step(
            **base,
            direction=_vector(axis, sign),
            travel_mm=travel,
            status="blocked",
            blocked_by=blocker[0],
        )
    assert first is not None
    return first


def plan_assembly(parts: list[Part], model: BuiltModel | None) -> list[Step]:
    if not parts:
        return []
    remaining = sorted(parts, key=lambda p: (-_volume(p), p.id))
    placed = [remaining.pop(0)]
    steps = [Step(index=0, part_id=placed[0].id, status="clear")]
    while remaining:
        linked = [p for p in remaining if _links(p, placed)]
        nxt = (
            min(linked, key=lambda p: p.id)
            if linked
            else min(remaining, key=lambda p: (p.position_mm[1], p.id))
        )
        remaining.remove(nxt)
        steps.append(_step(len(steps), nxt, placed, parts, model))
        placed.append(nxt)
    return steps
