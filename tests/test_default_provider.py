"""Default provider selection and no implicit demo (AGENT-LOOP-060, 061)."""

from pathlib import Path

import pytest

from src.app import create_default_app
from tests.api_helpers import client_for, new_project, parse_sse, post_run

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def _bare_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("TIMBER_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))


async def _config() -> dict:
    async with client_for(create_default_app()) as client:
        config = (await client.get("/api/config")).json()
    return {
        k: config[k] for k in ("provider", "has_key")
    }  # /config gained more keys (SETTINGS-004)


@pytest.mark.requirement("AGENT-LOOP-060.S1")
async def test_no_provider_and_no_key_defaults_to_keyless_openai() -> None:
    assert await _config() == {"provider": "openai", "has_key": False}


@pytest.mark.requirement("AGENT-LOOP-060.S2")
async def test_only_an_anthropic_key_selects_anthropic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-value")
    assert await _config() == {"provider": "anthropic", "has_key": True}


@pytest.mark.requirement("AGENT-LOOP-060.S3")
async def test_both_keys_prefer_openai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-value")
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    assert await _config() == {"provider": "openai", "has_key": True}


@pytest.mark.requirement("AGENT-LOOP-060.S4")
async def test_empty_provider_counts_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TIMBER_PROVIDER", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-value")
    assert (await _config())["provider"] == "anthropic"


@pytest.mark.requirement("AGENT-LOOP-060.S5")
async def test_explicit_provider_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TIMBER_PROVIDER", "anthropic")
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    assert await _config() == {"provider": "anthropic", "has_key": False}


@pytest.mark.requirement("AGENT-LOOP-061.S1")
async def test_keyless_default_run_fails_and_designs_nothing() -> None:
    async with client_for(create_default_app()) as client:
        project_id = await new_project(client)
        run_id = await post_run(client, project_id, "build a shelf")
        response = await client.get(f"/api/runs/{run_id}/events")
        events = [f["data"] for f in parse_sse(response.text)]
        detail = (await client.get(f"/api/projects/{project_id}")).json()
    final = events[-1]["payload"]
    assert (final["status"], final["error"]) == ("failed", "ProviderUnavailable")
    assert "step.started" not in [e["type"] for e in events]
    assert detail["current_revision"] is None
