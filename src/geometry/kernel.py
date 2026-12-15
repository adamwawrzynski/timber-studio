"""Geometry kernel port: types only. No CAD library, agent or API code is imported here."""

from dataclasses import dataclass
from typing import Protocol

from src.domain.models import Part

Point = tuple[float, float, float]


class GeometryError(Exception):
    """A part could not be built or looked up; `part_id` names the offender."""

    def __init__(self, part_id: str, reason: str) -> None:
        super().__init__(f"{part_id}: {reason}")
        self.part_id = part_id
        self.reason = reason


class KernelUnavailable(Exception):
    """The CAD library cannot be imported or used."""


@dataclass(frozen=True)
class PartMeasurement:
    volume_mm3: float
    bbox_min_mm: Point
    bbox_max_mm: Point
    is_valid: bool


@dataclass(frozen=True)
class Mesh:
    vertices_mm: tuple[Point, ...]
    triangles: tuple[tuple[int, int, int], ...]


class BuiltModel(Protocol):
    part_ids: list[str]
    joint_ids: list[
        str
    ]  # every joint whose partner is built: its solid is part of the model

    def measure(self, part_id: str) -> PartMeasurement: ...

    def common_volume_mm3(self, a: str, b: str) -> float: ...

    def distance_mm(self, a: str, b: str) -> float: ...

    def contact_area_mm2(self, a: str, b: str, tolerance_mm: float) -> float:
        """Largest-sum area where a face of `a` lies against a parallel face of `b` within `tolerance_mm`."""
        ...

    def mesh(self, part_id: str, tolerance_mm: float = 0.1) -> Mesh: ...

    def sweep_blocker(
        self,
        moving: str,
        fixed: list[str],
        direction: Point,
        distances_mm: list[float],
        tolerance_mm3: float,
    ) -> tuple[str, float] | None:
        """Shift `moving` by `direction * d` for each `d` in order; the first (fixed part id, d) whose overlap exceeds the tolerance, else None."""
        ...

    def joint_mesh(self, joint_id: str, tolerance_mm: float = 0.1) -> Mesh:
        """The joint's own solid (dowel, screw, tenon, dovetail), so a fastener is visible in the model."""
        ...


class GeometryKernel(Protocol):
    def build(self, parts: list[Part]) -> BuiltModel:
        """All-or-nothing; raises GeometryError(part_id) or KernelUnavailable."""
        ...
