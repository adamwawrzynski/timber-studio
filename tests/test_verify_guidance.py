"""Repair guidance attached to failing checks (gate feedback and the verify_design result)."""

from src.verify.gate import feedback_for
from src.verify.guidance import guidance_for
from src.verify.models import CheckResult, CheckStatus, Verdict, VerificationReport


def _fail(check_id: str, **details: object) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        status=CheckStatus.FAIL,
        required=True,
        message="bad",
        details=details,
    )


def test_interference_guidance_explains_joints_instead_of_overlap() -> None:
    text = guidance_for([_fail("part_interference")])
    for word in ("tenon", "mortise", "dowel", "screw", "touch"):
        assert word in text


def test_joint_guidance_is_per_failing_rule_and_shows_the_menu_once() -> None:
    joints = [{"joint_id": "J-001", "rule": "not_touching"}]
    text = guidance_for(
        [_fail("joint_validity", joints=joints), _fail("part_interference")]
    )
    assert "not_touching" in text and "too_wide" not in text
    assert text.count("add_joint kind=tenon") == 1


def test_feedback_keeps_check_lines_first_then_how_to_fix() -> None:
    report = VerificationReport(
        revision_id="r",
        revision_number=1,
        verdict=Verdict.REPAIR,
        summary="REPAIR",
        checks=[_fail("part_interference")],
    )
    lines, _, guidance = feedback_for(report).partition("\n\nHow to fix:\n")
    assert lines == "part_interference: FAIL - bad"
    assert "mortise" in guidance


def test_unknown_check_has_no_guidance() -> None:
    assert guidance_for([_fail("something_new")]) == ""
