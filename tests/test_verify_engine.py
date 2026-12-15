"""verify_revision: schema/geometry/interference/connectivity checks and fail-safe behaviour (VERIFY-003..007)."""

import subprocess
import sys
from datetime import datetime

import pytest

from src.domain.models import Joint, Part, Revision
from src.geometry import GeometryError, KernelUnavailable, PartMeasurement
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.engine import verify_revision
from src.verify.models import CheckStatus, Verdict, VerificationReport, VerifyConfig

IDS = [
    "schema_validity",
    "geometry_validity",
    "part_interference",
    "connectivity",
    "joint_validity",
    "fastening",
    "external_dimensions",
    "stock_fit",
    "tool_access",
    "structural_analysis",
]


def dowelled(a, b):
    """The same dowel stored on both parts, on the contact plane between boxes 100 mm apart along x."""
    side = {
        "id": "J-001",
        "kind": "dowel",
        "role": "hole",
        "position_mm": [50, 0, 0],
        "axis": "x",
        "width_mm": 10,
        "length_mm": 20,
    }
    a.joints, b.joints = (
        [Joint(with_part=b.id, **side)],
        [Joint(with_part=a.id, **side)],
    )
    return [a, b]


def box(pid, x=0.0, size=(100, 100, 100)):
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=list(size),
        position_mm=[x, 0, 0],
        material="oak",
        color="#c8a165",
    )


def revision(parts, rid="rev-1", number=1):
    return Revision(
        id=rid,
        number=number,
        run_id=None,
        summary="s",
        parts=parts,
        created_at=datetime(2026, 1, 1),
    )


def by_id(report: VerificationReport):
    return {c.check_id: c for c in report.checks}


@pytest.fixture(scope="module")
def kernel():
    k = CadQueryKernel()
    k.build([])  # warm-up: the first cadquery import is slow
    return k


class FakeModel:
    """Valid, touching-free model whose answers a test can override."""

    def __init__(self, parts, distance=0.0, common=0.0, distance_error=None):
        self.part_ids = [p.id for p in parts]
        self.joint_ids = []
        self._distance = distance
        self._common = common
        self._distance_error = distance_error

    def measure(self, part_id):
        return PartMeasurement(1.0, (0, 0, 0), (1, 1, 1), True)

    def common_volume_mm3(self, a, b):
        return self._common

    def distance_mm(self, a, b):
        if self._distance_error is not None:
            raise self._distance_error
        return self._distance

    def contact_area_mm2(self, a, b, tolerance_mm):
        return 1e6


class FakeKernel:
    def __init__(self, build_error=None, **model_kwargs):
        self._build_error = build_error
        self._model_kwargs = model_kwargs

    def build(self, parts):
        if self._build_error is not None:
            raise self._build_error
        return FakeModel(parts, **self._model_kwargs)


@pytest.mark.requirement("VERIFY-003.S1")
def test_well_formed_design_passes_schema_and_geometry(kernel):
    parts = [box("P-001", 0), box("P-002", 100), box("P-003", 200)]
    checks = by_id(verify_revision(revision(parts), kernel, VerifyConfig()))
    assert checks["schema_validity"].status is CheckStatus.PASS
    assert checks["geometry_validity"].status is CheckStatus.PASS


@pytest.mark.requirement("VERIFY-003.S2")
def test_empty_design_fails_and_blocks_kernel_checks():
    report = verify_revision(revision([]), FakeKernel(), VerifyConfig())
    checks = by_id(report)
    assert checks["schema_validity"].status is CheckStatus.FAIL
    for blocked in ("geometry_validity", "part_interference", "connectivity"):
        assert checks[blocked].status is CheckStatus.NOT_EVALUATED
        assert "schema_validity" in checks[blocked].message
    assert report.verdict is Verdict.REPAIR


@pytest.mark.requirement("VERIFY-003.S3")
def test_invalid_or_duplicate_parts_fail_schema_validity_by_id():
    invalid = Part.model_construct(
        **{**box("P-009").model_dump(), "size_mm": [0, 10, 10]}
    )
    only_invalid = by_id(verify_revision(revision([invalid]), FakeKernel()))
    dupes = by_id(
        verify_revision(revision([box("P-001", 0), box("P-001", 100)]), FakeKernel())
    )
    assert only_invalid["schema_validity"].status is CheckStatus.FAIL
    assert only_invalid["schema_validity"].part_ids == ["P-009"]
    assert dupes["schema_validity"].status is CheckStatus.FAIL
    assert dupes["schema_validity"].part_ids == ["P-001"]


@pytest.mark.requirement("VERIFY-003.S4")
def test_kernel_geometry_error_names_the_part_and_blocks_the_rest():
    kernel = FakeKernel(build_error=GeometryError("P-002", "degenerate"))
    checks = by_id(
        verify_revision(revision([box("P-001", 0), box("P-002", 100)]), kernel)
    )
    assert checks["geometry_validity"].status is CheckStatus.FAIL
    assert checks["geometry_validity"].part_ids == ["P-002"]
    assert checks["part_interference"].status is CheckStatus.NOT_EVALUATED
    assert checks["connectivity"].status is CheckStatus.NOT_EVALUATED


@pytest.mark.requirement("VERIFY-004.S1")
def test_overlapping_parts_fail_with_the_pair_and_the_volume(kernel):
    parts = [box("P-001", 0), box("P-002", 50)]
    report = verify_revision(revision(parts), kernel, VerifyConfig())
    check = by_id(report)["part_interference"]
    assert check.status is CheckStatus.FAIL
    assert check.part_ids == ["P-001", "P-002"]
    pair = check.details["pairs"][0]
    assert (pair["a"], pair["b"]) == ("P-001", "P-002")
    assert abs(pair["volume_mm3"] - 500_000) <= 0.01
    assert report.verdict is Verdict.REPAIR


@pytest.mark.requirement("VERIFY-004.S2")
def test_face_contact_and_a_single_part_are_allowed(kernel):
    touching = by_id(
        verify_revision(revision([box("P-001", 0), box("P-002", 100)]), kernel)
    )
    single = by_id(verify_revision(revision([box("P-001", 0)]), kernel))
    assert touching["part_interference"].status is CheckStatus.PASS
    assert single["part_interference"].status is CheckStatus.PASS


@pytest.mark.requirement("VERIFY-004.S3")
def test_overlap_below_the_tolerance_is_ignored(kernel):
    parts = [box("P-001", 0, (10, 1, 1)), box("P-002", 9.5, (10, 1, 1))]  # 0.5 mm3
    check = by_id(verify_revision(revision(parts), kernel))["part_interference"]
    assert check.status is CheckStatus.PASS


@pytest.mark.requirement("VERIFY-005.S1")
def test_touching_chain_is_connected(kernel):
    parts = [box("P-001", 0), box("P-002", 100), box("P-003", 200)]
    assert by_id(verify_revision(revision(parts), kernel))["connectivity"].status is (
        CheckStatus.PASS
    )


@pytest.mark.requirement("VERIFY-005.S2")
def test_floating_part_is_reported(kernel):
    parts = [box("P-001", 0), box("P-002", 100), box("P-003", 250)]
    check = by_id(verify_revision(revision(parts), kernel))["connectivity"]
    assert check.status is CheckStatus.FAIL
    assert check.details["components"] == [["P-001", "P-002"], ["P-003"]]
    assert check.part_ids == ["P-003"]


@pytest.mark.requirement("VERIFY-005.S3")
def test_contact_tolerance_is_inclusive(kernel):
    near = [box("P-001", 0), box("P-002", 100.4)]
    far = [box("P-001", 0), box("P-002", 100.6)]
    assert by_id(verify_revision(revision(near), kernel))["connectivity"].status is (
        CheckStatus.PASS
    )
    assert by_id(verify_revision(revision(far), kernel))["connectivity"].status is (
        CheckStatus.FAIL
    )


@pytest.mark.requirement("VERIFY-005.S4")
def test_edge_and_corner_contact_do_not_connect(kernel):
    # P-002 touches P-001 only along an edge (x and z both flush), P-003 only at a corner.
    edge = [
        box("P-001", 0),
        Part(**{**box("P-002", 100).model_dump(), "position_mm": [100, 0, 100]}),
    ]
    corner = [
        box("P-001", 0),
        Part(**{**box("P-003", 100).model_dump(), "position_mm": [100, 100, 100]}),
    ]
    for parts in (edge, corner):
        check = by_id(verify_revision(revision(parts), kernel))["connectivity"]
        assert check.status is CheckStatus.FAIL
        assert check.part_ids == ["P-002" if parts is edge else "P-003"]


@pytest.mark.requirement("VERIFY-005.S5")
def test_tiny_face_contact_is_not_a_joint(kernel):
    # 5 x 5 mm = 25 mm2 of face contact, below the 100 mm2 minimum
    parts = [
        box("P-001", 0),
        Part(
            **{
                **box("P-002", 100, (100, 5, 5)).model_dump(),
                "position_mm": [100, 47.5, 47.5],
            }
        ),
    ]
    check = by_id(verify_revision(revision(parts), kernel))["connectivity"]
    assert check.status is CheckStatus.FAIL
    parts[1] = Part(
        **{
            **parts[1].model_dump(),
            "size_mm": [100, 20, 20],
            "position_mm": [100, 40, 40],
        }
    )
    assert (
        by_id(verify_revision(revision(parts), kernel))["connectivity"].status
        is CheckStatus.PASS
    )


@pytest.mark.requirement("VERIFY-006.S1")
def test_unevaluated_areas_are_visible(kernel):
    parts = dowelled(box("P-001", 0), box("P-002", 100))
    report = verify_revision(revision(parts), kernel)
    assert [c.check_id for c in report.checks] == IDS
    checks = by_id(report)
    for name in ("external_dimensions", "structural_analysis"):
        assert checks[name].status is CheckStatus.NOT_EVALUATED
        assert checks[name].required is False
        assert checks[name].message
    assert checks["joint_validity"].status is CheckStatus.PASS
    assert report.verdict is Verdict.PASS


@pytest.mark.requirement("VERIFY-007.S1")
def test_same_input_same_report_and_no_agent_code_imported(kernel):
    rev = revision([box("P-001", 0), box("P-002", 50)])
    assert verify_revision(rev, kernel) == verify_revision(rev, kernel)
    code = (
        "import sys, src.verify.engine;"
        "bad = [m for m in sys.modules if m.split('.')[0] in "
        "('anthropic', 'openai', 'httpx') or m.startswith('src.agent')];"
        "print(bad)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "[]"


@pytest.mark.requirement("VERIFY-007.S2")
def test_unavailable_kernel_yields_an_inconclusive_verdict():
    report = verify_revision(
        revision([box("P-001", 0)]), FakeKernel(build_error=KernelUnavailable())
    )
    checks = by_id(report)
    assert checks["schema_validity"].status is CheckStatus.PASS
    for name in ("geometry_validity", "part_interference", "connectivity"):
        assert checks[name].status is CheckStatus.INCONCLUSIVE
        assert checks[name].message == "geometry kernel unavailable"
    assert report.verdict is Verdict.INCONCLUSIVE


@pytest.mark.requirement("VERIFY-007.S3")
def test_crashing_check_is_contained_and_does_not_leak_its_message():
    kernel = FakeKernel(distance_error=RuntimeError("secret-token"))
    report = verify_revision(revision([box("P-001", 0), box("P-002", 100)]), kernel)
    checks = by_id(report)
    assert checks["connectivity"].status is CheckStatus.INCONCLUSIVE
    assert checks["connectivity"].message == "RuntimeError"
    assert [c.check_id for c in report.checks] == IDS
    assert checks["schema_validity"].status is CheckStatus.PASS
    assert checks["geometry_validity"].status is CheckStatus.PASS
    assert checks["part_interference"].status is CheckStatus.PASS
    assert "secret-token" not in report.model_dump_json()
