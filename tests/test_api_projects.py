"""GET /api/projects (BACKEND-API-030)."""

import pytest

from src.domain.models import Part
from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio

KEYS = {"id", "name", "created_at", "updated_at", "message_count", "revision_count"}
PART = Part(
    id="P-001",
    name="Leg",
    kind="box",
    size_mm=[40, 750, 40],
    position_mm=[0, 375, 0],
    material="oak",
    color="#c9a66b",
)


@pytest.mark.requirement("BACKEND-API-030.S1")
async def test_empty_database_lists_nothing(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.get("/api/projects")
    assert (response.status_code, response.json()) == (200, [])


@pytest.mark.requirement("BACKEND-API-030.S2")
async def test_item_shape_and_counts(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        project_id = await new_project(client, "Shelf")
        store = app.state.store
        store.add_message(project_id, "user", "one")
        store.add_message(project_id, "assistant", "two")
        store.create_revision(project_id, None, "Add leg", [PART])
        (item,) = (await client.get("/api/projects")).json()
    assert set(item) == KEYS
    assert (item["id"], item["name"]) == (project_id, "Shelf")
    assert (item["message_count"], item["revision_count"]) == (2, 1)


@pytest.mark.requirement("BACKEND-API-030.S3")
async def test_newest_activity_first(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        a = await new_project(client, "A")
        b = await new_project(client, "B")
        assert [p["id"] for p in (await client.get("/api/projects")).json()] == [b, a]
        app.state.store.add_message(a, "user", "wake up")
        listed = (await client.get("/api/projects")).json()
    assert [p["id"] for p in listed] == [a, b]


@pytest.mark.requirement("BACKEND-API-030.S4")
async def test_empty_project_reports_creation_time(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        await new_project(client)
        (item,) = (await client.get("/api/projects")).json()
    assert item["updated_at"] == item["created_at"]
    assert (item["message_count"], item["revision_count"]) == (0, 0)
