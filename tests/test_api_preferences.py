import pytest

from tests.api_helpers import client_for, make_app

pytestmark = pytest.mark.anyio


@pytest.mark.requirement("PREFERENCES-002.S1")
async def test_create_and_list(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        r = await c.post(
            "/api/preferences",
            json={"text": "I only own hand tools", "category": "tools"},
        )
        listed = await c.get("/api/preferences")
    body = r.json()
    assert r.status_code == 201
    assert (body["id"], body["source"], body["status"]) == (
        "PREF-001",
        "user",
        "confirmed",
    )
    assert [x["id"] for x in listed.json()] == ["PREF-001"]


@pytest.mark.requirement("PREFERENCES-002.S2")
async def test_filter_by_status(tmp_path) -> None:
    app = make_app(tmp_path)
    app.state.store.preferences.create("confirmed one", "style", "user")
    app.state.store.preferences.create("proposed one", "style", "inferred")
    async with client_for(app) as c:
        r = await c.get("/api/preferences", params={"status": "proposed"})
    assert [x["text"] for x in r.json()] == ["proposed one"]


@pytest.mark.requirement("PREFERENCES-002.S3")
async def test_patch_updates_text_category_and_timestamp(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        before = (await c.post("/api/preferences", json={"text": "a"})).json()
        after = (
            await c.patch(
                "/api/preferences/PREF-001", json={"text": "b", "category": "budget"}
            )
        ).json()
    assert (after["text"], after["category"]) == ("b", "budget")
    assert after["updated_at"] > before["updated_at"]
    assert (after["id"], after["created_at"]) == (before["id"], before["created_at"])


@pytest.mark.requirement("PREFERENCES-002.S4")
async def test_confirm_proposed_keeps_source(tmp_path) -> None:
    app = make_app(tmp_path)
    app.state.store.preferences.create("inferred", "style", "inferred")
    async with client_for(app) as c:
        r = await c.post("/api/preferences/PREF-001/confirm")
    assert (r.json()["status"], r.json()["source"]) == ("confirmed", "inferred")


@pytest.mark.requirement("PREFERENCES-002.S5")
async def test_delete_and_unknown_ids(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        await c.post("/api/preferences", json={"text": "a"})
        deleted = await c.delete("/api/preferences/PREF-001")
        patched = await c.patch("/api/preferences/PREF-001", json={"text": "b"})
        confirmed = await c.post("/api/preferences/PREF-099/confirm")
    assert (deleted.status_code, patched.status_code, confirmed.status_code) == (
        204,
        404,
        404,
    )


@pytest.mark.requirement("PREFERENCES-002.S6")
async def test_invalid_input_is_rejected(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as c:
        blank = await c.post("/api/preferences", json={"text": "  "})
        await c.post("/api/preferences", json={"text": "ok"})
        bad_category = await c.patch(
            "/api/preferences/PREF-001", json={"category": "colour"}
        )
        bad_filter = await c.get("/api/preferences", params={"status": "pending"})
    assert [r.status_code for r in (blank, bad_category, bad_filter)] == [422] * 3
    assert [p.text for p in app.state.store.preferences.list()] == ["ok"]
