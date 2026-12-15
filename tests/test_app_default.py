from pathlib import Path

import pytest

from src.app import create_default_app
from tests.api_helpers import client_for, new_project, parse_sse, post_run


async def _events(client, run_id: str) -> list[dict]:
    response = await client.get(f"/api/runs/{run_id}/events")
    return [frame["data"] for frame in parse_sse(response.text)]


@pytest.mark.requirement("AGENT-LOOP-011.S1")
@pytest.mark.anyio
async def test_explicit_scripted_app_runs_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "scripted")
    async with client_for(create_default_app()) as client:
        project_id = await new_project(client)
        events = await _events(
            client, await post_run(client, project_id, "plant stand")
        )
        types = [e["type"] for e in events]
        assert types[0] == "run.started"
        assert types[-1] == "run.finished"
        assert events[-1]["payload"]["status"] == "completed"
        assert "assistant.message" in types
        assert types.count("step.started") == types.count("step.finished") >= 4
        assert types.count("revision.created") >= 4
        detail = (await client.get(f"/api/projects/{project_id}")).json()
        assert len(detail["current_revision"]["parts"]) >= 4


@pytest.mark.requirement("AGENT-LOOP-011.S2")
@pytest.mark.anyio
async def test_anthropic_without_key_starts_and_fails_the_run_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    async with client_for(create_default_app()) as client:
        config = (await client.get("/api/config")).json()
        assert (config["provider"], config["has_key"]) == ("anthropic", False)
        project_id = await new_project(client)
        events = await _events(client, await post_run(client, project_id))
        final = events[-1]["payload"]
        assert final["status"] == "failed"
        assert final["error"] == "ProviderUnavailable"
        assert "sk-" not in repr(events)


@pytest.mark.requirement("AGENT-LOOP-021.S3")
def test_unknown_provider_fails_at_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "bogus")
    with pytest.raises(ValueError, match="TIMBER_PROVIDER"):
        create_default_app()


@pytest.mark.requirement("AGENT-LOOP-021.S1")
@pytest.mark.anyio
async def test_openai_without_key_starts_and_fails_the_run_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    async with client_for(create_default_app()) as client:
        config = (await client.get("/api/config")).json()
        assert (config["provider"], config["has_key"]) == ("openai", False)
        project_id = await new_project(client)
        events = await _events(client, await post_run(client, project_id))
        final = events[-1]["payload"]
        assert final["status"] == "failed"
        assert final["error"] == "ProviderUnavailable"
        assert "sk-" not in repr(events)


@pytest.mark.requirement("AGENT-LOOP-021.S2")
@pytest.mark.anyio
async def test_openai_key_is_reported_and_never_echoed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-value-123")
    async with client_for(create_default_app()) as client:
        response = await client.get("/api/config")
        assert (response.json()["provider"], response.json()["has_key"]) == (
            "openai",
            True,
        )
        assert "test-value-123" not in response.text
