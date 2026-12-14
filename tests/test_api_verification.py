from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from src.api.verification_routes import make_verification_router
from src.domain.models import Part
from src.store.sqlite import Store
from src.verify.models import (
    CheckResult,
    CheckStatus,
    Verdict,
    VerificationReport,
)

pytestmark = pytest.mark.anyio

PART = Part(
    id="P-001",
    name="Leg",
    kind="box",
    size_mm=[40, 750, 40],
    position_mm=[0, 375, 0],
    material="oak",
    color="#c9a66b",
)


def report_for(revision) -> VerificationReport:
    return VerificationReport(
        revision_id=revision.id,
        revision_number=revision.number,
        verdict=Verdict.PASS,
        summary="PASS - 1 of 1 required checks passed",
        checks=[
            CheckResult(
                check_id="schema_validity",
                status=CheckStatus.PASS,
                required=True,
                message="ok",
            )
        ],
    )


def verify_step(
    store: Store,
    run_id: str,
    step_id: str,
    output: dict[str, Any],
    status: str = "ok",
    name: str = "verify_design",
) -> None:
    store.append_event(
        run_id,
        "step.started",
        {"step_id": step_id, "kind": "check", "name": name, "phase": None, "input": {}},
    )
    store.append_event(
        run_id,
        "step.finished",
        {
            "step_id": step_id,
            "status": status,
            "output": output,
            "duration_ms": 1,
            "error": None,
        },
    )


def setup() -> tuple[Store, httpx.AsyncClient, str, str]:
    store = Store()
    app = FastAPI()
    app.include_router(make_verification_router(store), prefix="/api")
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )
    project_id = store.create_project("Table").id
    return store, client, project_id, store.create_run(project_id)


@pytest.mark.requirement("VERIFY-008.S2")
async def test_endpoint_returns_report_of_current_revision() -> None:
    store, client, project_id, run_id = setup()
    revision = store.create_revision(project_id, run_id, "first", [PART])
    report = report_for(revision)
    verify_step(store, run_id, "s1", report.model_dump(mode="json"))
    async with client:
        response = await client.get(f"/api/projects/{project_id}/verification")
    body = response.json()
    assert response.status_code == 200
    assert body["revision_number"] == revision.number
    assert body["stale"] is False
    assert body["report"] == report.model_dump(mode="json")


@pytest.mark.requirement("VERIFY-008.S3")
async def test_newer_revision_makes_report_stale() -> None:
    store, client, project_id, run_id = setup()
    first = store.create_revision(project_id, run_id, "first", [PART])
    verify_step(store, run_id, "s1", report_for(first).model_dump(mode="json"))
    second = store.create_revision(project_id, run_id, "second", [PART, PART])
    async with client:
        response = await client.get(f"/api/projects/{project_id}/verification")
    body = response.json()
    assert body["revision_number"] == second.number
    assert body["stale"] is True
    assert body["report"]["stale"] is True
    assert body["report"]["revision_number"] == first.number
    assert {c["status"] for c in body["report"]["checks"]} == {"STALE"}


@pytest.mark.requirement("VERIFY-008.S4")
async def test_no_report_and_unknown_project() -> None:
    store, client, project_id, run_id = setup()
    revision = store.create_revision(project_id, run_id, "first", [PART])
    async with client:
        empty = await client.get(f"/api/projects/{project_id}/verification")
        unknown = await client.get("/api/projects/nope/verification")
    assert empty.status_code == 200
    assert empty.json() == {
        "revision_number": revision.number,
        "report": None,
        "stale": False,
    }
    assert unknown.status_code == 404
    assert "detail" in unknown.json()


@pytest.mark.requirement("VERIFY-008.S5")
async def test_failed_and_malformed_steps_are_ignored() -> None:
    store, client, project_id, run_id = setup()
    revision = store.create_revision(project_id, run_id, "first", [PART])
    good = report_for(revision).model_dump(mode="json")
    verify_step(store, run_id, "s1", good)
    verify_step(store, run_id, "s2", {"nonsense": True})
    verify_step(store, run_id, "s3", good | {"summary": "newer but failed"}, "error")
    verify_step(store, run_id, "s4", good | {"summary": "other tool"}, name="add_part")
    async with client:
        response = await client.get(f"/api/projects/{project_id}/verification")
    assert response.json()["report"] == good
