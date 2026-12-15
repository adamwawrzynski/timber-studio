"""plan_assembly: order, approach direction, motion check wording (ASSEMBLY-001..004)."""

from itertools import pairwise
from typing import Any

import pytest

from src.assembly.plan import plan_assembly
from src.domain.models import Joint, Part
from src.geometry.kernel import GeometryError


def box(pid: str, size, pos, joints=None) -> Part:
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=list(size),
        position_mm=list(pos),
        material="oak",
        color="#c8a165",
        joints=joints or [],
    )


def joint(jid: str, partner: str, kind="tenon", axis="y", glue=False) -> Joint:
    return Joint(
        id=jid,
        kind=kind,
        role="tenon" if kind in ("tenon", "dovetail") else "hole",
        with_part=partner,
        position_mm=[0, 0, 0],
        axis=axis,
        width_mm=10,
        length_mm=30,
        glue=glue,
    )


class FakeModel:
    """Answers `sweep_blocker` from a script: {moving part id: (blocker, distance) | None}."""

    def __init__(self, blockers: dict[str, Any] | None = None) -> None:
        self.blockers = blockers or {}
        self.calls: list[tuple[str, tuple[str, ...], tuple[float, ...], int]] = []

    def sweep_blocker(self, moving, fixed, direction, distances_mm, tolerance_mm3):
        self.calls.append((moving, tuple(fixed), tuple(direction), len(distances_mm)))
        return self.blockers.get(moving)


TOP = box("P-001", (1000, 40, 600), (0, 720, 0))


def leg_with_tenon() -> list[Part]:
    top = TOP.model_copy(update={"joints": [joint("J-001", "P-002")]})
    leg = box("P-002", (60, 700, 60), (400, 350, 200), [joint("J-001", "P-001")])
    return [top, leg]


@pytest.mark.requirement("ASSEMBLY-001.S1")
def test_order_follows_size_then_joints_then_height():
    top = TOP.model_copy(update={"joints": [joint("J-001", "P-002")]})
    leg = box("P-002", (60, 700, 60), (400, 350, 200), [joint("J-001", "P-001")])
    cap = box("P-003", (100, 20, 100), (0, 700, 0))
    shelf = box("P-004", (800, 20, 400), (0, 100, 0))
    steps = plan_assembly([cap, shelf, leg, top], FakeModel())
    assert [s.part_id for s in steps] == ["P-001", "P-002", "P-004", "P-003"]
    assert [s.index for s in steps] == [0, 1, 2, 3]


@pytest.mark.requirement("ASSEMBLY-001.S2")
def test_no_parts_no_steps():
    assert plan_assembly([], FakeModel()) == []


@pytest.mark.requirement("ASSEMBLY-002.S1")
def test_tenoned_leg_moves_along_the_joint_axis():
    model = FakeModel()
    first, leg = plan_assembly(leg_with_tenon(), model)
    assert first.direction is None and first.travel_mm is None
    assert leg.direction == [
        0,
        1,
        0,
    ]  # the leg is below the top, so it moves up into it
    assert 740 <= leg.travel_mm <= 2000  # a bound on the model's height, rotation-safe
    # the kernel is asked to retreat the part opposite its motion, against the placed parts only
    moving, fixed, retreat, _ = model.calls[0]
    assert (moving, fixed, retreat) == ("P-002", ("P-001",), (0, -1, 0))


@pytest.mark.requirement("ASSEMBLY-002.S2")
def test_opposite_approaches_are_inconclusive():
    floor = box(
        "P-001",
        (1000, 20, 400),
        (0, 10, 0),
        [joint("J-1", "P-002"), joint("J-2", "P-003")],
    )
    left = box(
        "P-002",
        (20, 800, 400),
        (-400, 400, 0),
        [joint("J-1", "P-001"), joint("J-3", "P-004", "dowel", "x")],
    )
    right = box(
        "P-003",
        (20, 800, 400),
        (400, 400, 0),
        [joint("J-2", "P-001"), joint("J-4", "P-004", "dowel", "x")],
    )
    shelf = box(
        "P-004",
        (780, 20, 400),
        (0, 300, 0),
        [joint("J-3", "P-002", "dowel", "x"), joint("J-4", "P-003", "dowel", "x")],
    )
    steps = plan_assembly([floor, left, right, shelf], FakeModel())
    assert [s.part_id for s in steps] == ["P-001", "P-002", "P-003", "P-004"]
    assert (steps[3].status, steps[3].reason) == (
        "inconclusive",
        "conflicting_directions",
    )


@pytest.mark.requirement("ASSEMBLY-002.S3")
def test_dovetail_and_coincident_centres_are_inconclusive():
    top = TOP.model_copy(update={"joints": [joint("J-001", "P-002", "dovetail")]})
    leg = box(
        "P-002", (60, 700, 60), (400, 350, 200), [joint("J-001", "P-001", "dovetail")]
    )
    assert plan_assembly([top, leg], FakeModel())[1].reason == "unsupported_joint"
    level = box("P-002", (60, 700, 60), (400, 720, 200), [joint("J-001", "P-001")])
    top = TOP.model_copy(update={"joints": [joint("J-001", "P-002")]})
    assert plan_assembly([top, level], FakeModel())[1].reason == "no_direction"


@pytest.mark.requirement("ASSEMBLY-002.S4")
def test_loose_part_uses_the_first_clear_direction():
    base = box("P-001", (1000, 40, 600), (0, 20, 0))
    shelf = box("P-002", (400, 20, 300), (0, 200, 0))
    # lowering from above is blocked, sliding in along +x is clear
    model = FakeModel()

    def sweep(moving, fixed, direction, distances_mm, tolerance_mm3):
        return ("P-001", 1.0) if tuple(direction) == (0, 1, 0) else None

    model.sweep_blocker = sweep  # type: ignore[method-assign]
    step = plan_assembly([base, shelf], model)[1]
    assert (step.status, step.direction) == ("clear", [1, 0, 0])


@pytest.mark.requirement("ASSEMBLY-003.S1")
def test_clear_path_counts_its_samples():
    model = FakeModel()
    leg = plan_assembly(leg_with_tenon(), model)[1]
    assert (leg.status, leg.blocked_by) == ("clear", None)
    assert (
        leg.samples == model.calls[0][3] > 11
    )  # finer than ten: steps follow the part's thinnest side


@pytest.mark.requirement("ASSEMBLY-003.S2")
def test_blocked_path_names_the_blocker():
    leg = plan_assembly(leg_with_tenon(), FakeModel({"P-002": ("P-001", 100.0)}))[1]
    assert (leg.status, leg.blocked_by) == ("blocked", "P-001")


@pytest.mark.requirement("ASSEMBLY-003.S3")
def test_no_kernel_is_inconclusive_not_an_error():
    steps = plan_assembly(leg_with_tenon(), None)
    assert steps[0].status == "clear"
    assert (steps[1].status, steps[1].reason) == ("inconclusive", "kernel_unavailable")
    assert steps[1].direction == [0, 1, 0]  # the plan is still known


@pytest.mark.requirement("ASSEMBLY-003.S4")
def test_a_failing_sweep_is_inconclusive():
    class Broken(FakeModel):
        def sweep_blocker(self, *args, **kwargs):
            raise GeometryError("P-002", "kernel failed")

    step = plan_assembly(leg_with_tenon(), Broken())[1]
    assert (step.status, step.reason) == ("inconclusive", "kernel_unavailable")


@pytest.mark.requirement("ASSEMBLY-004.S1")
def test_tools_follow_joint_kinds():
    base = box(
        "P-001",
        (1000, 40, 600),
        (0, 20, 0),
        [joint("J-1", "P-002", "dowel", glue=True), joint("J-2", "P-002", "screw")],
    )
    part = box(
        "P-002",
        (100, 20, 100),
        (0, 100, 0),
        [joint("J-1", "P-001", "dowel", glue=True), joint("J-2", "P-001", "screw")],
    )
    step = plan_assembly([base, part], FakeModel())[1]
    assert step.joint_ids == ["J-1", "J-2"]
    assert step.tools == ["drill", "screwdriver", "glue", "clamp"]


@pytest.mark.requirement("ASSEMBLY-003.S5")
def test_samples_are_denser_for_thin_parts():
    class Spy(FakeModel):
        def sweep_blocker(self, moving, fixed, direction, distances_mm, tolerance_mm3):
            self.gaps = [b - a for a, b in pairwise(distances_mm[1:])]

    base = box("P-001", (1000, 40, 600), (0, 20, 0))
    plate = box(
        "P-002", (400, 20, 300), (0, 200, 0)
    )  # 20 mm thick: steps of at most 10 mm
    model = Spy()
    step = plan_assembly([base, plate], model)[1]
    assert max(model.gaps) <= 10 + 1e-9 and step.samples > 100
