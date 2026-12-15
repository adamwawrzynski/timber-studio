"""CadQuery adapter for the geometry kernel port.

`cadquery` is imported on the first `build` (it takes ~3 s warm and far longer cold), never at
module import or construction, so an app without a working kernel still starts. OCC's global state
is not assumed thread-safe: every entry point that touches the kernel holds one process-wide lock.
"""

import math
import threading
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from src.domain.models import Joint, Part
from src.geometry.kernel import (
    GeometryError,
    KernelUnavailable,
    Mesh,
    PartMeasurement,
    Point,
)

_LOCK = threading.Lock()
_P = ParamSpec("_P")
_R = TypeVar("_R")
_AXES = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


def _locked(fn: Callable[_P, _R]) -> Callable[_P, _R]:
    @wraps(fn)
    def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        with _LOCK:
            return fn(*args, **kwargs)

    return wrapper


def _build_solid(cq: Any, part: Part) -> Any:
    sx, sy, sz = part.size_mm
    if part.kind not in ("box", "cylinder", "tapered_leg"):
        raise GeometryError(part.id, f"unsupported kind {part.kind!r}")
    values = [*part.size_mm, *part.position_mm, *part.rotation_deg]
    if not all(math.isfinite(v) for v in values) or min(part.size_mm) <= 0:
        raise GeometryError(part.id, "size must be positive and all numbers finite")
    if part.kind == "cylinder":
        solid = cq.Solid.makeCylinder(
            sx / 2, sy, pnt=cq.Vector(0, -sy / 2, 0), dir=cq.Vector(0, 1, 0)
        )
    elif part.kind == "tapered_leg":
        solid = _tapered(cq, sx, sy, sz, part.taper_ratio)
    else:
        solid = cq.Solid.makeBox(sx, sy, sz, pnt=cq.Vector(-sx / 2, -sy / 2, -sz / 2))
    # three.js XYZ Euler order = Rx·Ry·Rz about world axes, so Z acts first. Never assume a
    # library Euler convention.
    for axis, angle in zip("zyx", reversed(part.rotation_deg), strict=True):
        solid = solid.rotate((0, 0, 0), _AXES[axis], angle)
    return solid.translate(tuple(part.position_mm))


def _tapered(cq: Any, sx: float, sy: float, sz: float, ratio: float) -> Any:
    """Straight loft: the full section at the top (+y), the section scaled by `ratio` at the bottom."""

    def ring(y: float, k: float) -> Any:
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        return cq.Wire.makePolygon(
            [cq.Vector(cx * sx / 2 * k, y, cz * sz / 2 * k) for cx, cz in corners],
            close=True,
        )

    return cq.Solid.makeLoft([ring(-sy / 2, ratio), ring(sy / 2, 1.0)], True)


_ACROSS = {
    "x": ("y", "z"),
    "y": ("x", "z"),
    "z": ("x", "y"),
}  # (width axis, thickness axis)


def _dovetail(cq: Any, joint: Joint, sign: int) -> Any:
    """A frustum widening along the axis: width_mm at the socket end, 70 % of it at the tail's root.

    shortcut: the flare is a fixed 70 %, upgrade to a slope (1:6 softwood, 1:8 hardwood) when it matters.
    """
    axis = cq.Vector(*_AXES[joint.axis])
    wide = cq.Vector(*_AXES[_ACROSS[joint.axis][0]])
    deep = cq.Vector(*_AXES[_ACROSS[joint.axis][1]])
    half_t = (joint.thickness_mm or joint.width_mm) / 2

    def ring(at: float, half_w: float) -> Any:
        centre = cq.Vector(*joint.position_mm) + axis * (sign * at)
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        return cq.Wire.makePolygon(
            [centre + wide * (a * half_w) + deep * (b * half_t) for a, b in corners],
            close=True,
        )

    half_l = joint.length_mm / 2
    return cq.Solid.makeLoft(
        [ring(-half_l, joint.width_mm * 0.35), ring(half_l, joint.width_mm / 2)], True
    )


def _joint_tool(cq: Any, joint: Joint, sign: int) -> Any:
    """The solid a joint adds or removes: centred at the joint position, `length_mm` long along its axis."""
    if joint.kind == "dovetail":
        return _dovetail(cq, joint, sign)
    axis = _AXES[joint.axis]
    start = cq.Vector(*joint.position_mm) - cq.Vector(*axis) * (joint.length_mm / 2)
    if joint.role == "hole":
        return cq.Solid.makeCylinder(
            joint.width_mm / 2, joint.length_mm, pnt=start, dir=cq.Vector(*axis)
        )
    thickness = joint.thickness_mm or joint.width_mm
    extent = {joint.axis: joint.length_mm}
    extent[_ACROSS[joint.axis][0]] = joint.width_mm
    extent[_ACROSS[joint.axis][1]] = thickness
    box = cq.Solid.makeBox(extent["x"], extent["y"], extent["z"])
    centre = cq.Vector(extent["x"] / 2, extent["y"] / 2, extent["z"] / 2)
    return box.translate(cq.Vector(*joint.position_mm) - centre)


def _toward_socket(part: Part, partner: Part, joint: Joint) -> int:
    """+1 when the joint's socket lies on the positive side of its axis (the way a dovetail widens)."""
    i = "xyz".index(joint.axis)
    tail, socket = (part, partner) if joint.role != "mortise" else (partner, part)
    return 1 if socket.position_mm[i] >= tail.position_mm[i] else -1


def _joint_tools(cq: Any, parts: list[Part]) -> dict[str, Any]:
    """One solid per joint id, shared by both joined parts and kept in the model as the visible fastener."""
    by_id = {p.id: p for p in parts}
    tools: dict[str, Any] = {}
    for part in parts:
        for joint in part.joints:
            partner = by_id.get(joint.with_part)
            if partner is None or joint.id in tools:
                continue  # joint_validity reports a missing partner; the build fails only for real faults
            try:
                tools[joint.id] = _joint_tool(
                    cq, joint, _toward_socket(part, partner, joint)
                )
            except Exception as exc:
                raise GeometryError(
                    part.id, f"joint failed: {type(exc).__name__}"
                ) from exc
    return tools


def _apply_joints(solid: Any, part: Part, tools: dict[str, Any]) -> Any:
    for joint in part.joints:
        if joint.id not in tools:
            continue
        tool = tools[joint.id]
        solid = solid.fuse(tool).clean() if joint.role == "tenon" else solid.cut(tool)
    return solid


def _mesh(solid: Any, tolerance_mm: float) -> Mesh:
    vertices, triangles = solid.tessellate(tolerance_mm, 0.2)
    return Mesh(
        vertices_mm=tuple((v.x, v.y, v.z) for v in vertices),
        triangles=tuple((i, j, k) for i, j, k in triangles),
    )


class _BuiltModel:
    def __init__(self, solids: dict[str, Any], joints: dict[str, Any]) -> None:
        self._solids = solids
        self._joints = joints
        self.part_ids = list(solids)
        self.joint_ids = list(joints)

    def _get(self, part_id: str) -> Any:
        try:
            return self._solids[part_id]
        except KeyError:
            raise GeometryError(part_id, "unknown part id") from None

    @_locked
    def measure(self, part_id: str) -> PartMeasurement:
        solid = self._get(part_id)
        box = solid.BoundingBox()
        return PartMeasurement(
            volume_mm3=solid.Volume(),
            bbox_min_mm=(box.xmin, box.ymin, box.zmin),
            bbox_max_mm=(box.xmax, box.ymax, box.zmax),
            is_valid=bool(solid.isValid()),
        )

    # shortcut: pairwise queries are O(n²) over parts, fine for tens of parts; add a bbox pre-filter
    # when a design reaches hundreds.
    @_locked
    def common_volume_mm3(self, a: str, b: str) -> float:
        sa, sb = self._get(a), self._get(b)
        return sa.intersect(sb).Volume()

    @_locked
    def distance_mm(self, a: str, b: str) -> float:
        sa, sb = self._get(a), self._get(b)
        return sa.distance(sb)

    @_locked
    def contact_area_mm2(self, a: str, b: str, tolerance_mm: float) -> float:
        # Planar faces only (curved ones are ignored): a face pair is "in contact" when the planes are parallel
        # and at most `tolerance_mm` apart; slide one face into the other's plane and intersect them.
        sa, sb = self._get(a), self._get(b)
        total = 0.0
        planar_a = [f for f in sa.Faces() if f.geomType() == "PLANE"]
        planar_b = [f for f in sb.Faces() if f.geomType() == "PLANE"]
        for fa in planar_a:
            na = fa.normalAt()
            for fb in planar_b:
                if abs(na.dot(fb.normalAt())) < 0.9999:
                    continue
                gap = (fb.Center() - fa.Center()).dot(na)
                if abs(gap) > tolerance_mm:
                    continue
                total += fa.intersect(fb.translate(na * -gap)).Area()
        return total

    @_locked
    def sweep_blocker(
        self,
        moving: str,
        fixed: list[str],
        direction: Point,
        distances_mm: list[float],
        tolerance_mm3: float,
    ) -> tuple[str, float] | None:
        solid = self._get(moving)
        others = [(f, self._get(f)) for f in fixed]
        for d in distances_mm:
            shifted = solid.translate(tuple(c * d for c in direction))
            a = shifted.BoundingBox()
            for fid, other in others:
                b = other.BoundingBox()
                apart = (
                    a.xmax <= b.xmin or b.xmax <= a.xmin
                    or a.ymax <= b.ymin or b.ymax <= a.ymin
                    or a.zmax <= b.zmin or b.zmax <= a.zmin
                )  # fmt: skip
                if not apart and shifted.intersect(other).Volume() > tolerance_mm3:
                    return fid, d
        return None

    @_locked
    def mesh(self, part_id: str, tolerance_mm: float = 0.1) -> Mesh:
        return _mesh(self._get(part_id), tolerance_mm)

    @_locked
    def joint_mesh(self, joint_id: str, tolerance_mm: float = 0.1) -> Mesh:
        if joint_id not in self._joints:
            raise GeometryError(joint_id, "unknown joint id")
        return _mesh(self._joints[joint_id], tolerance_mm)


class CadQueryKernel:
    @_locked
    def build(self, parts: list[Part]) -> _BuiltModel:
        try:
            import cadquery as cq
        except ImportError as exc:
            raise KernelUnavailable(
                f"cadquery cannot be imported: {type(exc).__name__}"
            ) from exc
        solids: dict[str, Any] = {}
        for part in parts:
            if part.id in solids:
                raise GeometryError(part.id, "duplicate part id")
            try:
                solids[part.id] = _build_solid(cq, part)
            except GeometryError:
                raise
            except Exception as exc:
                raise GeometryError(
                    part.id, f"kernel failed: {type(exc).__name__}"
                ) from exc
        tools = _joint_tools(cq, parts)
        for part in parts:
            if part.joints:
                try:
                    solids[part.id] = _apply_joints(solids[part.id], part, tools)
                except Exception as exc:
                    raise GeometryError(
                        part.id, f"joint failed: {type(exc).__name__}"
                    ) from exc
        return _BuiltModel(solids, tools)
