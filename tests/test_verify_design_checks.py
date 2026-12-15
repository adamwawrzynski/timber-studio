"""joint_validity, stock_fit, tool_access and external_dimensions (VERIFY-013..016)."""

from datetime import datetime

import pytest

from src.domain.models import Joint, Part, Revision
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.engine import verify_revision
from src.verify.models import CheckStatus, DimensionTarget, Verdict, VerifyConfig


def part(pid, size=(100, 100, 100), pos=(0, 0, 0), kind="box", rot=(0, 0, 0), **kw):
    return Part(
        id=pid,
        name=pid,
        kind=kind,
        size_mm=list(size),
        position_mm=list(pos),
        rotation_deg=list(rot),
        material="oak",
        color="#c8a165",
        **kw,
    )


def joint(role, with_part, **kw):
    base = {
        "id": "J-001",
        "kind": "tenon" if role != "hole" else "dowel",
        "role": role,
        "with_part": with_part,
        "position_mm": [0, 20, 0],
        "axis": "y",
        "width_mm": 20,
        "length_mm": 40,
    }
    return Joint(**(base | kw))


def revision(parts):
    return Revision(
        id="rev-1",
        number=1,
        run_id=None,
        summary="s",
        parts=parts,
        created_at=datetime(2026, 1, 1),
    )


def checks(parts, kernel, config=None):
    report = verify_revision(revision(parts), kernel, config or VerifyConfig())
    return {c.check_id: c for c in report.checks}, report


@pytest.fixture(scope="module")
def kernel():
    k = CadQueryKernel()
    k.build([])
    return k


def tenon_pair(post_kw=None, rail_kw=None, rail_y=10, mirror=True, **joint_kw):
    post = part(
        "P-001",
        pos=(0, 70, 0),
        joints=[joint("tenon", "P-002", **(post_kw or {}), **joint_kw)],
    )
    rail = part(
        "P-002",
        (300, 20, 300),
        (0, rail_y, 0),
        joints=[joint("mortise", "P-001", **(rail_kw or {}), **joint_kw)]
        if mirror
        else [],
    )
    return [post, rail]


@pytest.mark.requirement("VERIFY-013.S1")
def test_no_joints_is_a_vacuous_pass_and_a_valid_joint_passes(kernel):
    plain, _ = checks([part("P-001"), part("P-002", pos=(100, 0, 0))], kernel)
    assert plain["joint_validity"].status is CheckStatus.PASS
    assert plain["joint_validity"].message == "no joints are modelled"
    valid, _ = checks(tenon_pair(), kernel)
    assert valid["joint_validity"].status is CheckStatus.PASS
    assert valid["joint_validity"].required is True


@pytest.mark.requirement("VERIFY-013.S2")
def test_broken_joints_fail_with_the_rule_that_broke(kernel):
    cases = {
        "partner_missing": [
            tenon_pair()[0].model_copy(update={"joints": [joint("tenon", "P-9")]})
        ],
        "mirror_missing": tenon_pair(mirror=False),
        "not_touching": tenon_pair(rail_y=-40),
        "too_long": tenon_pair(length_mm=500),
        "too_wide": tenon_pair(width_mm=150),
    }
    for rule, parts in cases.items():
        found, report = checks(parts, kernel)
        check = found["joint_validity"]
        assert check.status is CheckStatus.FAIL, rule
        assert check.details["joints"][0] == {"joint_id": "J-001", "rule": rule}
        assert "J-001" in check.message
        assert report.verdict is Verdict.REPAIR


@pytest.mark.requirement("VERIFY-014.S1")
def test_ordinary_parts_fit_stock(kernel):
    parts = [
        part("P-001", (1200, 25, 600), (0, 0, 0)),
        part("P-002", (720, 45, 45), (2000, 0, 0)),
        part("P-003", (40, 300, 40), (3000, 0, 0), kind="cylinder"),
    ]
    found, _ = checks(parts, kernel)
    assert found["stock_fit"].status is CheckStatus.PASS


@pytest.mark.requirement("VERIFY-014.S2")
def test_oversized_parts_warn_without_blocking(kernel):
    parts = [
        part("P-001", (3000, 25, 300)),
        part("P-002", (400, 150, 150), (3000, 0, 0)),
    ]
    found, _ = checks(parts, kernel)
    check = found["stock_fit"]
    assert check.status is CheckStatus.WARNING and check.required is False
    assert check.part_ids == ["P-001", "P-002"] and "2440" in check.message
    # a lone oversized part cannot make the verdict worse than the required checks decide
    _, report = checks([part("P-001", (3000, 25, 300))], kernel)
    assert report.verdict is Verdict.PASS


@pytest.mark.requirement("VERIFY-015.S1")
def test_rectilinear_designs_need_only_hand_tools(kernel):
    parts = tenon_pair()
    parts[1] = parts[1].model_copy(update={"rotation_deg": [0, 90, 0]})
    found, _ = checks(parts, kernel)
    assert found["tool_access"].status is CheckStatus.PASS
    assert "hand saw" in found["tool_access"].message


@pytest.mark.requirement("VERIFY-015.S2")
def test_angled_turned_and_oversized_bore_parts_warn(kernel):
    parts = [
        part("P-001", rot=(0, 30, 0)),
        part("P-002", (40, 300, 40), (500, 0, 0), kind="cylinder"),
        part("P-003", pos=(1000, 0, 0), joints=[joint("hole", "P-004", width_mm=30)]),
        part("P-004", pos=(1100, 0, 0), joints=[joint("hole", "P-003", width_mm=30)]),
    ]
    found, report = checks(parts, kernel)
    check = found["tool_access"]
    assert check.status is CheckStatus.WARNING and check.required is False
    assert {r["reason"] for r in check.details["reasons"]} == {
        "angled_cut",
        "turned_part",
        "drill_too_large",
    }
    assert report.verdict is not Verdict.PASS or check.required is False


@pytest.mark.requirement("VERIFY-016.S1")
def test_without_targets_nothing_is_claimed(kernel):
    found, _ = checks([part("P-001")], kernel)
    check = found["external_dimensions"]
    assert check.status is CheckStatus.NOT_EVALUATED and check.required is False
    assert check.message == "no dimension requirements are recorded yet"


def table():
    return [part("P-001", (600, 720, 400), (0, 360, 0))]


@pytest.mark.requirement("VERIFY-016.S2")
def test_targets_that_hold_pass(kernel):
    cfg = VerifyConfig(
        dimension_targets=[
            DimensionTarget(axis="y", min_mm=700, max_mm=760),
            DimensionTarget(axis="x", max_mm=650),
        ]
    )
    found, _ = checks(table(), kernel, cfg)
    assert found["external_dimensions"].status is CheckStatus.PASS
    assert found["external_dimensions"].required is True


@pytest.mark.requirement("VERIFY-016.S3")
def test_a_missed_target_demands_repair(kernel):
    cfg = VerifyConfig(dimension_targets=[DimensionTarget(axis="y", min_mm=800)])
    found, report = checks(table(), kernel, cfg)
    check = found["external_dimensions"]
    assert check.status is CheckStatus.FAIL
    assert abs(check.details["misses"][0]["actual_mm"] - 720) < 0.01
    assert report.verdict is Verdict.REPAIR


def dowelled_pair(glue=False, kind="dowel"):
    """A post standing on a rail, fastened by a dowel (or screw) on the contact plane."""
    side = {"kind": kind, "position_mm": [0, 20, 0], "width_mm": 10, "glue": glue}
    post, rail = tenon_pair()
    post.joints = [joint("hole", "P-002", **side)]
    rail.joints = [joint("hole", "P-001", **side)]
    return [post, rail]


@pytest.mark.requirement("VERIFY-017.S1")
def test_touching_parts_without_a_joint_fail_fastening(kernel):
    parts = tenon_pair()
    loose = [p.model_copy(update={"joints": []}) for p in parts]
    found, report = checks(loose, kernel)
    check = found["fastening"]
    assert check.status is CheckStatus.FAIL and check.required is True
    assert check.part_ids == ["P-001", "P-002"]
    assert check.details["unfastened"] == [{"a": "P-001", "b": "P-002"}]
    assert report.verdict is Verdict.REPAIR


@pytest.mark.requirement("VERIFY-017.S2")
def test_every_fastener_kind_satisfies_fastening(kernel):
    for parts in (
        tenon_pair(),
        dowelled_pair(),
        dowelled_pair(glue=True),
        dowelled_pair(kind="screw"),
        tenon_pair(kind="dovetail"),
    ):
        found, report = checks(parts, kernel)
        assert found["fastening"].status is CheckStatus.PASS, parts[0].joints
        assert report.verdict is Verdict.PASS


@pytest.mark.requirement("VERIFY-017.S3")
def test_a_joint_missing_from_the_model_fails_fastening(kernel):
    lone = tenon_pair()[0].model_copy(update={"joints": [joint("tenon", "P-9")]})
    found, _ = checks([lone, part("P-002", (300, 20, 300), (0, 10, 0))], kernel)
    assert found["fastening"].status is CheckStatus.FAIL
    assert found["fastening"].details["not_in_model"] == ["J-001"]
