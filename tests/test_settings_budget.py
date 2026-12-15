import pytest

from src.app import create_default_app
from tests.api_helpers import client_for, make_app, new_project, parse_sse, post_run

pytestmark = pytest.mark.anyio


@pytest.mark.requirement("SETTINGS-006.S1")
async def test_a_run_uses_the_limit_set_before_it_started(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "scripted")
    app = create_default_app()
    async with client_for(app) as c:
        await c.patch("/api/settings", json={"max_iterations": 1})
        pid = await new_project(c)
        run_id = await post_run(c, pid, "plant stand")
        await app.state.manager.wait(run_id)
        events = [
            f["data"]
            for f in parse_sse((await c.get(f"/api/runs/{run_id}/events")).text)
        ]
    final = events[-1]["payload"]
    assert (final["status"], final["usage"]["iterations"]) == ("budget_exceeded", 1)


@pytest.mark.requirement("SETTINGS-006.S2")
async def test_raising_doubles_up_to_the_ceiling(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        first = (await c.post("/api/settings/budget/raise")).json()
        last = first
        for _ in range(6):
            last = (await c.post("/api/settings/budget/raise")).json()
        stored = (await c.get("/api/settings")).json()
    assert first == {"max_iterations": 16, "max_tool_calls": 80, "raised": True}
    assert last == {"max_iterations": 64, "max_tool_calls": 200, "raised": False}
    assert (stored["max_iterations"], stored["max_tool_calls"]) == (64, 200)


@pytest.mark.requirement("SETTINGS-006.S3")
async def test_the_model_catalog_carries_capability_notes(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        body = (await c.get("/api/settings/models")).json()
    assert set(body["providers"]) == {"anthropic", "openai"}
    for provider, models in body["providers"].items():
        assert body["defaults"][provider] in {m["id"] for m in models}
        for m in models:
            assert {
                "id",
                "label",
                "vision",
                "tool_calling",
                "approx_usd_per_iteration",
            } <= set(m)
            assert m["approx_usd_per_iteration"] > 0
