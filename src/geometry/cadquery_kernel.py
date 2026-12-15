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
from src.geometry.kernel import GeometryError, KernelUnavailable, Mesh, PartMeasurement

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


def _joint_tool(cq: Any, joint: Joint) -> Any:
    """The solid a joint adds or removes: centred at the joint position, `length_mm` long along its axis."""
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


def _apply_joints(cq: Any, solid: Any, part: Part, present: set[str]) -> Any:
    for joint in part.joints:
        if joint.with_part not in present:
            continue  # joint_validity reports it; the build stays all-or-nothing for real faults only
        tool = _joint_tool(cq, joint)
        solid = solid.fuse(tool).clean() if joint.role == "tenon" else solid.cut(tool)
    return solid


class _BuiltModel:
    def __init__(self, solids: dict[str, Any]) -> None:
        self._solids = solids
        self.part_ids = list(solids)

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
    def mesh(self, part_id: str, tolerance_mm: float = 0.1) -> Mesh:
        vertices, triangles = self._get(part_id).tessellate(tolerance_mm, 0.2)
        return Mesh(
            vertices_mm=tuple((v.x, v.y, v.z) for v in vertices),
            triangles=tuple((i, j, k) for i, j, k in triangles),
        )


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
        present = {p.id for p in parts}
        for part in parts:
            if part.joints:
                try:
                    solids[part.id] = _apply_joints(cq, solids[part.id], part, present)
                except Exception as exc:
                    raise GeometryError(
                        part.id, f"joint failed: {type(exc).__name__}"
                    ) from exc
        return _BuiltModel(solids)
