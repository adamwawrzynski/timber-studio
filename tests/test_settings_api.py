import logging
from typing import Any

import pytest

from src.agent.runner import make_runner
from src.api.runs import Settings
from tests.agent_fakes import FakeProvider
from tests.api_helpers import client_for, make_app, new_project, post_run

pytestmark = pytest.mark.anyio

KEY = "sk-ant-SECRET-1234567890"


def anthropic_app(tmp_path, **kw: Any):
    kw.setdefault("settings", Settings(provider="anthropic", model="m"))
    return make_app(tmp_path, **kw)


@pytest.mark.requirement("SETTINGS-001.S1")
async def test_defaults_and_shape(tmp_path) -> None:
    async with client_for(anthropic_app(tmp_path)) as c:
        body = (await c.get("/api/settings")).json()
    assert body == {
        "provider": "anthropic",
        "model": "m",
        "max_iterations": 8,
        "max_tool_calls": 40,
        "max_context_turns": 8,
        "max_context_tokens": 60000,
        "autonomy": "agentic",
        "detail_level": "basic",
        "keys": {"anthropic": "none", "openai": "none"},
        "key_status": "unverified",
        "ceilings": {
            "max_iterations": 64,
            "max_tool_calls": 200,
            "max_context_turns": 64,
            "max_context_tokens": 1000000,
        },
    }


@pytest.mark.requirement("SETTINGS-001.S2")
async def test_patch_validates_bounds(tmp_path) -> None:
    async with client_for(anthropic_app(tmp_path)) as c:
        zero = await c.patch("/api/settings", json={"max_iterations": 0})
        yolo = await c.patch("/api/settings", json={"autonomy": "yolo"})
        unchanged = (await c.get("/api/settings")).json()
        ok = await c.patch(
            "/api/settings", json={"max_iterations": 12, "autonomy": "ask"}
        )
        switched = await c.patch("/api/settings", json={"provider": "openai"})
    assert (zero.status_code, yolo.status_code) == (422, 422)
    assert (unchanged["max_iterations"], unchanged["autonomy"]) == (8, "agentic")
    assert (ok.json()["max_iterations"], ok.json()["autonomy"]) == (12, "ask")
    assert (
        switched.json()["model"] == "gpt-4.1-mini"
    )  # provider switch resets the model to its default


@pytest.mark.requirement("SETTINGS-001.S3")
async def test_non_secret_settings_survive_a_restart_and_keys_do_not(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.app import create_default_app

    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "d.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "anthropic")
    async with client_for(create_default_app()) as c:
        await c.patch(
            "/api/settings", json={"max_iterations": 12, "max_tool_calls": 33}
        )
        assert (
            await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        ).status_code == 204
    async with client_for(create_default_app()) as c:
        body = (await c.get("/api/settings")).json()
    assert (body["max_iterations"], body["max_tool_calls"]) == (12, 33)
    assert body["keys"]["anthropic"] == "none"


class _Boom:
    """Provider whose failure message echoes the key, like a careless SDK error."""

    async def complete(self, *_a: Any, **_k: Any) -> Any:
        raise RuntimeError(f"upstream said: bad key {KEY}")


@pytest.mark.requirement("SETTINGS-002.S1")
async def test_the_key_never_appears_in_outputs(
    tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    app = anthropic_app(tmp_path, runner=make_runner(lambda: _Boom(), []))  # type: ignore[arg-type]
    caplog.set_level(logging.DEBUG)
    async with client_for(app) as c:
        assert (
            await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        ).status_code == 204
        pid = await new_project(c)
        run_id = await post_run(c, pid)
        await app.state.manager.wait(run_id)
        seen = [
            (await c.get("/api/config")).text,
            (await c.get("/api/settings")).text,
            (await c.get(f"/api/runs/{run_id}")).text,
            (await c.get(f"/api/projects/{pid}/messages")).text,
            str(dict((await c.get("/api/config")).headers)),
        ]
        run = (await c.get(f"/api/runs/{run_id}")).json()
    assert run["events"][-1]["payload"]["error"] == "RuntimeError"
    assert all(KEY not in text for text in seen)
    assert KEY not in caplog.text and "bad key" in caplog.text  # logged, but redacted
    assert KEY not in repr(app.state.settings) and KEY not in str(
        app.state.settings.__dict__.get("api_key")
    )


@pytest.mark.requirement("SETTINGS-002.S2")
async def test_the_key_is_not_written_to_the_database(tmp_path) -> None:
    app = anthropic_app(tmp_path)
    async with client_for(app) as c:
        await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        await c.patch("/api/settings", json={"max_iterations": 9})
    app.state.store.close()
    assert KEY.encode() not in (tmp_path / "t.db").read_bytes()


@pytest.mark.requirement("SETTINGS-002.S3")
async def test_malformed_keys_get_an_inline_field_error(tmp_path) -> None:
    async with client_for(anthropic_app(tmp_path)) as c:
        for bad in ("", "sk-ant- with space", "sk-ant-" + "x" * 300, "abc"):
            r = await c.put("/api/settings/keys/anthropic", json={"api_key": bad})
            assert r.status_code == 422 and r.json()["detail"].startswith("api_key:")
            assert bad not in r.text or bad == ""
        keys = (await c.get("/api/settings")).json()["keys"]
    assert keys["anthropic"] == "none"


@pytest.mark.requirement("SETTINGS-002.S4")
async def test_byok_off_refuses_keys(tmp_path) -> None:
    app = anthropic_app(
        tmp_path, settings=Settings(provider="anthropic", model="m", byok=False)
    )
    async with client_for(app) as c:
        r = await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        keys = (await c.get("/api/settings")).json()["keys"]
    assert r.status_code == 403 and keys["anthropic"] == "none"


class _Ok:
    async def complete(self, *_a: Any, **_k: Any) -> Any:
        return object()


class _AuthError(Exception):
    status_code = 401


class _Rejects:
    async def complete(self, *_a: Any, **_k: Any) -> Any:
        raise _AuthError(f"invalid x-api-key {KEY}")


@pytest.mark.requirement("SETTINGS-003.S1")
async def test_a_working_key_tests_ok(tmp_path) -> None:
    app = anthropic_app(tmp_path)
    app.state.provider_builder = lambda s: _Ok()
    async with client_for(app) as c:
        await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        r = await c.post("/api/settings/test")
    assert r.json() == {"ok": True}


@pytest.mark.requirement("SETTINGS-003.S2")
async def test_a_rejected_key_is_reported_by_reason_and_blocks_runs(tmp_path) -> None:
    app = anthropic_app(tmp_path)
    app.state.provider_builder = lambda s: _Rejects()
    async with client_for(app) as c:
        await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        tested = await c.post("/api/settings/test")
        pid = await new_project(c)
        run = await c.post(f"/api/projects/{pid}/runs", json={"message": "hi"})
    assert tested.json() == {"ok": False, "reason": "invalid_key"}
    assert KEY not in tested.text and KEY not in run.text
    assert run.status_code == 422 and run.json()["detail"]


@pytest.mark.requirement("SETTINGS-003.S3")
async def test_a_new_key_clears_the_invalid_state(tmp_path) -> None:
    app = anthropic_app(tmp_path, runner=make_runner(lambda: FakeProvider([]), []))  # type: ignore[arg-type]
    app.state.provider_builder = lambda s: _Rejects()
    async with client_for(app) as c:
        await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        await c.post("/api/settings/test")
        pid = await new_project(c)
        blocked = await c.post(f"/api/projects/{pid}/runs", json={"message": "hi"})
        await c.put(
            "/api/settings/keys/anthropic", json={"api_key": "sk-ant-NEW-KEY-0000"}
        )
        again = await c.post(f"/api/projects/{pid}/runs", json={"message": "hi"})
    assert (blocked.status_code, again.status_code) == (422, 202)


@pytest.mark.requirement("SETTINGS-004.S1")
async def test_config_shape_and_key_storage(tmp_path) -> None:
    app = anthropic_app(
        tmp_path,
        settings=Settings(provider="anthropic", model="m", api_key="sk-ant-ENV"),
    )
    async with client_for(app) as c:
        before = (await c.get("/api/config")).json()
        await c.put("/api/settings/keys/anthropic", json={"api_key": KEY})
        after = (await c.get("/api/config")).json()
    assert before["key_storage"] == "environment" and after["key_storage"] == "memory"
    assert before["capabilities"] == {
        "live_agent": True,
        "byok": True,
        "custom_code": False,
    }
    assert (after["model"], after["autonomy"], after["limits"]) == (
        "m",
        "agentic",
        {"max_iterations": 8, "max_tool_calls": 40},
    )
    assert "sk-ant-ENV" not in str(before) and KEY not in str(after)


@pytest.mark.requirement("SETTINGS-004.S2")
async def test_live_agent_off_blocks_runs(tmp_path) -> None:
    app = make_app(tmp_path, settings=Settings(provider="scripted", live_agent=False))
    async with client_for(app) as c:
        pid = await new_project(c)
        r = await c.post(f"/api/projects/{pid}/runs", json={"message": "hi"})
        runs = (await c.get(f"/api/projects/{pid}/runs")).json()
    assert r.status_code == 403 and runs == []
