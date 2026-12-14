import pytest
from pydantic import ValidationError

from src.verify.models import (
    CheckResult,
    CheckStatus,
    Verdict,
    VerificationReport,
    VerifyConfig,
    decide,
    mark_stale,
)


def check(status: str, *, required: bool = True, cid: str = "c") -> CheckResult:
    return CheckResult(
        check_id=cid, status=CheckStatus(status), required=required, message="m"
    )


def report(rev: str = "R1") -> VerificationReport:
    checks = [
        CheckResult(check_id="a", status=CheckStatus.PASS, required=True, message="ok"),
        CheckResult(
            check_id="b",
            status=CheckStatus.FAIL,
            required=True,
            message="bad",
            part_ids=["P-001"],
            details={"pairs": [{"a": "P-001", "b": "P-002", "volume_mm3": 5.0}]},
        ),
    ]
    return VerificationReport(
        revision_id=rev,
        revision_number=1,
        verdict=decide(checks),
        summary="REPAIR - b: bad",
        checks=checks,
    )


@pytest.mark.requirement("VERIFY-001.S1")
def test_report_round_trips_through_json() -> None:
    original = report()
    again = VerificationReport.model_validate(original.model_dump(mode="json"))
    assert again == original
    minimal = CheckResult.model_validate(
        {"check_id": "a", "status": "PASS", "required": True, "message": "ok"}
    )
    assert minimal.part_ids == [] and minimal.details == {}
    assert original.stale is False


@pytest.mark.requirement("VERIFY-001.S2")
def test_unknown_status_and_verdict_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CheckResult.model_validate(
            {"check_id": "a", "status": "OK", "required": True, "message": "m"}
        )
    data = report().model_dump(mode="json") | {"verdict": "FAIL"}
    with pytest.raises(ValidationError):
        VerificationReport.model_validate(data)


@pytest.mark.requirement("VERIFY-002.S1")
def test_warnings_and_non_required_checks_do_not_block_a_pass() -> None:
    checks = [
        check("PASS", cid="a"),
        check("WARNING", cid="b"),
        check("NOT_EVALUATED", required=False, cid="c"),
        check("FAIL", required=False, cid="d"),
    ]
    assert decide(checks) is Verdict.PASS


@pytest.mark.requirement("VERIFY-002.S2")
def test_failing_required_check_demands_repair_even_beside_inconclusive() -> None:
    assert decide([check("FAIL"), check("INCONCLUSIVE")]) is Verdict.REPAIR


@pytest.mark.requirement("VERIFY-002.S3")
def test_inconclusive_or_not_evaluated_required_check_is_inconclusive() -> None:
    assert decide([check("INCONCLUSIVE"), check("PASS")]) is Verdict.INCONCLUSIVE
    assert decide([check("NOT_EVALUATED"), check("PASS")]) is Verdict.INCONCLUSIVE


@pytest.mark.requirement("VERIFY-002.S4")
def test_nothing_verified_is_not_a_pass() -> None:
    assert decide([]) is Verdict.INCONCLUSIVE
    assert decide([check("FAIL", required=False)]) is Verdict.INCONCLUSIVE


@pytest.mark.requirement("VERIFY-008.S1")
def test_mark_stale_is_pure_and_idempotent_on_current_reports() -> None:
    original = report("R1")
    snapshot = original.model_copy(deep=True)
    assert mark_stale(original, "R1") == original
    stale = mark_stale(original, "R2")
    assert stale.stale is True
    assert stale.verdict is Verdict.INCONCLUSIVE
    assert {c.status for c in stale.checks} == {CheckStatus.STALE}
    assert stale.summary != original.summary
    assert original == snapshot  # input untouched


def test_verify_config_defaults() -> None:
    config = VerifyConfig()
    assert (config.interference_tolerance_mm3, config.contact_tolerance_mm) == (
        1.0,
        0.5,
    )
