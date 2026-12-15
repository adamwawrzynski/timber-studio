"""GET /projects/{id}/revisions/{n}/verification (add-revision-history-api)."""

import pytest

from tests.test_api_verification import PART, report_for, setup, verify_step

pytestmark = pytest.mark.anyio


@pytest.mark.requirement("VERIFY-012.S1")
async def test_older_revision_keeps_its_own_report() -> None:
    store, client, project_id, run_id = setup()
    first = store.create_revision(project_id, run_id, "first", [PART])
    old = report_for(first).model_copy(update={"summary": "REPAIR - old"})
    verify_step(store, run_id, "s1", old.model_dump(mode="json"))
    second = store.create_revision(project_id, run_id, "second", [PART, PART])
    new = report_for(second)
    verify_step(store, run_id, "s2", new.model_dump(mode="json"))
    async with client:
        older = await client.get(f"/api/projects/{project_id}/revisions/1/verification")
        latest = await client.get(f"/api/projects/{project_id}/verification")
    assert older.status_code == 200
    assert older.json() == {
        "revision_number": 1,
        "report": old.model_dump(mode="json"),
        "stale": False,
    }
    assert latest.json()["report"] == new.model_dump(mode="json")


@pytest.mark.requirement("VERIFY-012.S2")
async def test_unverified_revision_has_no_report() -> None:
    store, client, project_id, run_id = setup()
    first = store.create_revision(project_id, run_id, "first", [PART])
    verify_step(store, run_id, "s1", report_for(first).model_dump(mode="json"))
    store.create_revision(project_id, None, "Restored from Rev.01", [PART])
    async with client:
        response = await client.get(
            f"/api/projects/{project_id}/revisions/2/verification"
        )
    assert response.json() == {"revision_number": 2, "report": None, "stale": False}


@pytest.mark.requirement("VERIFY-012.S3")
async def test_unknown_targets_are_404() -> None:
    store, client, project_id, run_id = setup()
    store.create_revision(project_id, run_id, "first", [PART])
    async with client:
        unknown_project = await client.get(
            "/api/projects/nope/revisions/1/verification"
        )
        unknown_revision = await client.get(
            f"/api/projects/{project_id}/revisions/9/verification"
        )
    assert (unknown_project.status_code, unknown_revision.status_code) == (404, 404)
