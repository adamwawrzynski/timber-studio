"""Restore and diff of revisions (add-revision-history-api)."""

from pathlib import Path

import pytest

from src.domain.models import Part
from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio


def part(pid: str, x: float = 0, **kw: object) -> Part:
    return Part(
        id=pid,
        name=f"Part {pid}",
        kind="box",
        size_mm=[100, 100, 100],
        position_mm=[x, 50, 0],
        material="oak",
        color="#c9a66b",
        **kw,  # type: ignore[arg-type]
    )


@pytest.mark.requirement("BACKEND-API-040.S1")
async def test_restore_appends_a_copy_and_leaves_the_original(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        r1 = store.create_revision(
            pid, None, "one", [part("P-001"), part("P-002", 200)]
        )
        r2 = store.create_revision(
            pid, None, "two", [part("P-001"), part("P-002", 200), part("P-003", 400)]
        )
        response = await client.post(f"/api/projects/{pid}/revisions/1/restore")
        listing = await client.get(f"/api/projects/{pid}/revisions")
    body = response.json()
    assert response.status_code == 201
    assert body["number"] == 3
    assert body["summary"] == "Restored from Rev.01"
    assert body["run_id"] is None
    assert body["parts"] == [p.model_dump() for p in r1.parts]
    assert len(listing.json()) == 3
    assert store.get_revision(pid, 1) == r1
    assert store.get_revision(pid, 2) == r2


@pytest.mark.requirement("BACKEND-API-040.S2")
async def test_restore_never_deletes(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        store.create_revision(pid, None, "one", [part("P-001")])
        failed = store.create_revision(
            pid, None, "broken", [part("P-001"), part("P-002")]
        )
        await client.post(f"/api/projects/{pid}/revisions/1/restore")
        await client.post(f"/api/projects/{pid}/revisions/1/restore")
        listing = (await client.get(f"/api/projects/{pid}/revisions")).json()
    assert [r["number"] for r in listing] == [1, 2, 3, 4]
    assert store.get_revision(pid, 2) == failed
    assert store.current_revision(pid).number == 4  # type: ignore[union-attr]


@pytest.mark.requirement("BACKEND-API-040.S3")
async def test_restore_rejects_unknown_targets_and_active_run(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        store.create_revision(pid, None, "one", [part("P-001")])
        unknown_project = await client.post("/api/projects/nope/revisions/1/restore")
        unknown_revision = await client.post(
            f"/api/projects/{pid}/revisions/99/restore"
        )
        store.create_run(pid)  # status running
        active = await client.post(f"/api/projects/{pid}/revisions/1/restore")
        count = len(store.list_revisions(pid))
    assert (
        unknown_project.status_code,
        unknown_revision.status_code,
        active.status_code,
    ) == (404, 404, 409)
    assert count == 1


@pytest.mark.requirement("BACKEND-API-041.S1")
async def test_diff_added_removed_modified(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        store.create_revision(pid, None, "one", [part("P-001"), part("P-002", 200)])
        store.create_revision(
            pid, None, "two", [part("P-002", 250), part("P-003", 400)]
        )
        response = await client.get(f"/api/projects/{pid}/revisions/1/diff/2")
    assert response.status_code == 200
    assert response.json() == {
        "from": 1,
        "to": 2,
        "added": ["P-003"],
        "removed": ["P-001"],
        "modified": [{"part_id": "P-002", "fields": ["position_mm"]}],
        "requirements_preserved": None,
    }


@pytest.mark.requirement("BACKEND-API-041.S2")
async def test_diff_is_symmetric_and_identity_is_empty(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        store.create_revision(pid, None, "one", [part("P-001"), part("P-002", 200)])
        store.create_revision(
            pid, None, "two", [part("P-002", 250), part("P-003", 400)]
        )
        back = (await client.get(f"/api/projects/{pid}/revisions/2/diff/1")).json()
        same = (await client.get(f"/api/projects/{pid}/revisions/1/diff/1")).json()
    assert back["added"] == ["P-001"] and back["removed"] == ["P-003"]
    assert back["modified"] == [{"part_id": "P-002", "fields": ["position_mm"]}]
    assert same["added"] == same["removed"] == same["modified"] == []


@pytest.mark.requirement("BACKEND-API-041.S3")
async def test_diff_unknown_targets(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        app.state.store.create_revision(pid, None, "one", [part("P-001")])
        codes = [
            (await client.get(url)).status_code
            for url in (
                "/api/projects/nope/revisions/1/diff/1",
                f"/api/projects/{pid}/revisions/1/diff/9",
                f"/api/projects/{pid}/revisions/9/diff/1",
            )
        ]
    assert codes == [404, 404, 404]
