import pytest

from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio


@pytest.mark.requirement("REQUIREMENTS-002.S1")
async def test_create_and_list(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        r = await c.post(
            f"/api/projects/{pid}/requirements",
            json={"text": "Shelf height 400 mm", "priority": "must"},
        )
        listed = await c.get(f"/api/projects/{pid}/requirements")
    body = r.json()
    assert r.status_code == 201
    assert (body["id"], body["source"], body["status"]) == (
        "REQ-001",
        "user",
        "confirmed",
    )
    assert [x["id"] for x in listed.json()] == ["REQ-001"]


@pytest.mark.requirement("REQUIREMENTS-002.S2")
async def test_patch_updates_text_priority_and_timestamp(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        before = (
            await c.post(f"/api/projects/{pid}/requirements", json={"text": "a"})
        ).json()
        after = (
            await c.patch(
                f"/api/projects/{pid}/requirements/REQ-001",
                json={"text": "b", "priority": "could"},
            )
        ).json()
    assert (after["text"], after["priority"]) == ("b", "could")
    assert after["updated_at"] > before["updated_at"]
    assert (after["id"], after["created_at"]) == (before["id"], before["created_at"])


@pytest.mark.requirement("REQUIREMENTS-002.S3")
async def test_confirm_proposed(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as c:
        pid = await new_project(c)
        app.state.store.requirements.create(pid, "inferred", "should", "inferred")
        r = await c.post(f"/api/projects/{pid}/requirements/REQ-001/confirm")
    assert (r.json()["status"], r.json()["source"]) == ("confirmed", "inferred")


@pytest.mark.requirement("REQUIREMENTS-002.S4")
async def test_delete_and_unknown_ids(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        await c.post(f"/api/projects/{pid}/requirements", json={"text": "a"})
        deleted = await c.delete(f"/api/projects/{pid}/requirements/REQ-001")
        patched = await c.patch(
            f"/api/projects/{pid}/requirements/REQ-001", json={"text": "x"}
        )
        unknown = await c.get("/api/projects/nope/requirements")
    assert (deleted.status_code, patched.status_code, unknown.status_code) == (
        204,
        404,
        404,
    )


@pytest.mark.requirement("REQUIREMENTS-002.S5")
async def test_invalid_input_is_rejected(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        blank = await c.post(f"/api/projects/{pid}/requirements", json={"text": "  "})
        await c.post(f"/api/projects/{pid}/requirements", json={"text": "ok"})
        bad = await c.patch(
            f"/api/projects/{pid}/requirements/REQ-001", json={"priority": "urgent"}
        )
        listed = await c.get(f"/api/projects/{pid}/requirements")
    assert (blank.status_code, bad.status_code) == (422, 422)
    assert listed.json()[0]["priority"] == "should"
