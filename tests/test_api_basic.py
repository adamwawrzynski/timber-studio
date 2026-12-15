import pytest

from src.api.runs import Settings
from src.domain.models import Part
from tests.api_helpers import client_for, make_app, new_project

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


@pytest.mark.requirement("BACKEND-API-004.S1")
async def test_health(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.get("/api/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.requirement("BACKEND-API-004.S2")
async def test_config_scripted(tmp_path) -> None:
    app = make_app(tmp_path, settings=Settings(provider="scripted"))
    async with client_for(app) as client:
        response = await client.get("/api/config")
    assert response.json()["provider"] == "scripted"
    assert response.json()["has_key"] is True


@pytest.mark.requirement("BACKEND-API-004.S3")
async def test_config_anthropic_without_key(tmp_path) -> None:
    app = make_app(tmp_path, settings=Settings(provider="anthropic", model="m"))
    async with client_for(app) as client:
        response = await client.get("/api/config")
    assert response.json()["provider"] == "anthropic"
    assert response.json()["has_key"] is False


@pytest.mark.requirement("BACKEND-API-004.S4")
async def test_config_never_leaks_key(tmp_path) -> None:
    app = make_app(
        tmp_path,
        settings=Settings(provider="anthropic", model="m", api_key="sk-test-secret"),
    )
    async with client_for(app) as client:
        response = await client.get("/api/config")
    assert response.json()["has_key"] is True
    assert "sk-test-secret" not in response.text


@pytest.mark.requirement("BACKEND-API-005.S1")
async def test_create_project(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.post("/api/projects", json={"name": "Plant stand"})
    body = response.json()
    assert response.status_code == 201
    assert body["name"] == "Plant stand" and body["id"] and body["created_at"]


@pytest.mark.requirement("BACKEND-API-005.S2")
@pytest.mark.parametrize("payload", [{}, {"name": ""}, {"name": "   "}])
async def test_blank_name_rejected(tmp_path, payload) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        response = await client.post("/api/projects", json=payload)
    assert response.status_code == 422


@pytest.mark.requirement("BACKEND-API-005.S3")
async def test_get_project_with_and_without_revisions(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        empty, full = await new_project(client), await new_project(client)
        app.state.store.create_revision(full, None, "first", [PART])
        app.state.store.create_revision(full, None, "second", [PART])
        first = (await client.get(f"/api/projects/{empty}")).json()
        second = (await client.get(f"/api/projects/{full}")).json()
    assert first["current_revision"] is None and first["project"]["id"] == empty
    assert second["current_revision"]["number"] == 2
    assert second["current_revision"]["parts"][0]["id"] == "P-001"


@pytest.mark.requirement("BACKEND-API-005.S4")
@pytest.mark.parametrize("suffix", ["", "/messages", "/revisions"])
async def test_unknown_project_is_404(tmp_path, suffix) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.get(f"/api/projects/nope{suffix}")
    assert response.status_code == 404 and "detail" in response.json()


@pytest.mark.requirement("BACKEND-API-005.S5")
async def test_revision_listing_and_fetch(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        app.state.store.create_revision(pid, None, "first", [PART])
        app.state.store.create_revision(pid, None, "second", [PART, PART])
        listing = (await client.get(f"/api/projects/{pid}/revisions")).json()
        one = await client.get(f"/api/projects/{pid}/revisions/1")
        missing = await client.get(f"/api/projects/{pid}/revisions/9")
    assert [r["parts_count"] for r in listing] == [1, 2] and all(
        "parts" not in r for r in listing
    )
    assert one.json()["parts"][0]["id"] == "P-001"
    assert missing.status_code == 404


@pytest.mark.requirement("BACKEND-API-005.S6")
async def test_messages_oldest_first(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        app.state.store.add_message(pid, "user", "hello", None)
        app.state.store.add_message(pid, "assistant", "hi", None)
        messages = (await client.get(f"/api/projects/{pid}/messages")).json()
    assert [(m["role"], m["text"]) for m in messages] == [
        ("user", "hello"),
        ("assistant", "hi"),
    ]


@pytest.mark.requirement("BACKEND-API-012.S2")
async def test_runs_of_unknown_project_is_404(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.get("/api/projects/nope/runs")
    assert response.status_code == 404 and "detail" in response.json()
