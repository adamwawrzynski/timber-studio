"""GET /projects/{id}/revisions/{n}/assembly (ASSEMBLY-005)."""

from pathlib import Path

import httpx
import pytest

from src.domain.models import Part
from tests.api_helpers import make_app

pytestmark = pytest.mark.anyio


def part(pid: str, y: float) -> Part:
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=[600, 18, 400],
        position_mm=[0, y, 0],
        material="oak",
        color="#c9a66b",
    )


def setup(tmp_path: Path) -> tuple[httpx.AsyncClient, str]:
    app = make_app(tmp_path)  # no kernel: the plan is still returned, inconclusive
    store = app.state.store
    project_id = store.create_project("Table").id
    store.create_revision(
        project_id, None, "first", [part("P-001", 9), part("P-002", 100)]
    )
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ), project_id


@pytest.mark.requirement("ASSEMBLY-005.S1")
async def test_endpoint_returns_the_plan(tmp_path: Path) -> None:
    client, project_id = setup(tmp_path)
    async with client:
        response = await client.get(f"/api/projects/{project_id}/revisions/1/assembly")
    assert response.status_code == 200
    body = response.json()
    assert body["revision_number"] == 1
    assert [(s["index"], s["part_id"]) for s in body["steps"]] == [
        (0, "P-001"),
        (1, "P-002"),
    ]
    assert body["steps"][1]["status"] == "inconclusive"


@pytest.mark.requirement("ASSEMBLY-005.S2")
async def test_unknown_revision_is_404(tmp_path: Path) -> None:
    client, project_id = setup(tmp_path)
    async with client:
        revision = await client.get(f"/api/projects/{project_id}/revisions/99/assembly")
        project = await client.get("/api/projects/nope/revisions/1/assembly")
    assert revision.status_code == project.status_code == 404
