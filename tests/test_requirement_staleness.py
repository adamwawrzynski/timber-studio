import pytest

from src.verify.models import CheckResult, CheckStatus, Verdict, VerificationReport
from tests.test_api_verification import PART, setup, verify_step

pytestmark = pytest.mark.anyio


def _report(revision, depends_on: list[str]) -> dict:
    checks = [
        CheckResult(
            check_id="dimension_conformance",
            status=CheckStatus.PASS,
            required=True,
            message="ok",
            requirement_ids=depends_on,
        ),
        CheckResult(
            check_id="schema_validity",
            status=CheckStatus.PASS,
            required=True,
            message="ok",
        ),
    ]
    return VerificationReport(
        revision_id=revision.id,
        revision_number=revision.number,
        verdict=Verdict.PASS,
        summary="PASS",
        checks=checks,
    ).model_dump(mode="json")


async def _verification(client, project_id) -> dict:
    async with client:
        return (await client.get(f"/api/projects/{project_id}/verification")).json()


@pytest.mark.requirement("REQUIREMENTS-004.S1")
async def test_edit_marks_only_the_dependent_check_stale() -> None:
    store, client, project_id, run_id = setup()
    store.requirements.create(project_id, "height 400", "must", "user")
    revision = store.create_revision(project_id, run_id, "first", [PART])
    verify_step(store, run_id, "s1", _report(revision, ["REQ-001"]))
    store.requirements.update(project_id, "REQ-001", text="height 450")
    body = await _verification(client, project_id)
    by_id = {c["check_id"]: c for c in body["report"]["checks"]}
    assert by_id["dimension_conformance"]["status"] == "STALE"
    assert "REQ-001" in by_id["dimension_conformance"]["message"]
    assert by_id["schema_validity"]["status"] == "PASS"
    assert body["report"]["verdict"] == "INCONCLUSIVE"
    assert "REQ-001" in body["report"]["summary"]


@pytest.mark.requirement("REQUIREMENTS-004.S2")
async def test_edit_before_the_check_ran_does_not_stale_it() -> None:
    store, client, project_id, run_id = setup()
    store.requirements.create(project_id, "height 400", "must", "user")
    store.requirements.update(project_id, "REQ-001", text="height 450")
    revision = store.create_revision(project_id, run_id, "first", [PART])
    verify_step(store, run_id, "s1", _report(revision, ["REQ-001"]))
    body = await _verification(client, project_id)
    assert [c["status"] for c in body["report"]["checks"]] == ["PASS", "PASS"]
    assert body["report"]["verdict"] == "PASS"


@pytest.mark.requirement("REQUIREMENTS-004.S3")
async def test_confirming_does_not_stale_a_check() -> None:
    store, client, project_id, run_id = setup()
    store.requirements.create(project_id, "maybe oak", "should", "inferred")
    revision = store.create_revision(project_id, run_id, "first", [PART])
    verify_step(store, run_id, "s1", _report(revision, ["REQ-001"]))
    store.requirements.confirm(project_id, "REQ-001")
    body = await _verification(client, project_id)
    assert [c["status"] for c in body["report"]["checks"]] == ["PASS", "PASS"]
