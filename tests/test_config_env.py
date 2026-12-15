"""Settings from the environment and a `.env` file (AGENT-LOOP-050..054)."""

from pathlib import Path
from types import SimpleNamespace

import pytest

import src.app
from src.agent.types import Budget
from src.app import create_default_app
from tests.api_helpers import client_for, new_project, parse_sse, post_run

KEY = "test-value-123"


def _track(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    # load_dotenv writes into os.environ: register the names so monkeypatch removes them again.
    for name in names:
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)


def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **values: str) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    for name, value in values.items():
        monkeypatch.setenv(name, value)


async def _run_started(client) -> dict:
    project_id = await new_project(client)
    run_id = await post_run(client, project_id)
    response = await client.get(f"/api/runs/{run_id}/events")
    return next(f["data"] for f in parse_sse(response.text))["payload"]


def _capture_runner(monkeypatch: pytest.MonkeyPatch) -> dict:
    captured: dict = {}
    real = src.app.make_runner

    def spy(*args, **kwargs):
        captured.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(src.app, "make_runner", spy)
    return captured


@pytest.mark.requirement("AGENT-LOOP-050.S1")
@pytest.mark.anyio
async def test_values_from_dotenv_are_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    _track(monkeypatch, "TIMBER_PROVIDER", "OPENAI_API_KEY")
    monkeypatch.delenv("TIMBER_ENV_FILE")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(f"TIMBER_PROVIDER=openai\nOPENAI_API_KEY={KEY}\n")
    async with client_for(create_default_app()) as client:
        response = await client.get("/api/config")
        assert (response.json()["provider"], response.json()["has_key"]) == (
            "openai",
            True,
        )
        assert KEY not in response.text


@pytest.mark.requirement("AGENT-LOOP-050.S2")
@pytest.mark.anyio
async def test_real_environment_wins_over_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_PROVIDER="anthropic")
    monkeypatch.delenv("TIMBER_ENV_FILE")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("TIMBER_PROVIDER=openai\n")
    async with client_for(create_default_app()) as client:
        assert (await client.get("/api/config")).json()["provider"] == "anthropic"


@pytest.mark.requirement("AGENT-LOOP-050.S3")
@pytest.mark.anyio
async def test_missing_dotenv_is_fine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    monkeypatch.delenv("TIMBER_ENV_FILE")
    for name in ("TIMBER_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    async with client_for(create_default_app()) as client:
        config = (await client.get("/api/config")).json()
        assert (config["provider"], config["has_key"]) == ("openai", False)


@pytest.mark.requirement("AGENT-LOOP-050.S4")
@pytest.mark.anyio
async def test_env_file_override_and_empty_means_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    _track(monkeypatch, "TIMBER_PROVIDER", "TIMBER_MODEL", "OPENAI_API_KEY")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("TIMBER_PROVIDER=anthropic\n")
    other = tmp_path / "other.env"
    other.write_text("TIMBER_PROVIDER=openai\nTIMBER_MODEL=\nOPENAI_API_KEY=\n")
    monkeypatch.setenv("TIMBER_ENV_FILE", str(other))
    async with client_for(create_default_app()) as client:
        config = (await client.get("/api/config")).json()
        assert (config["provider"], config["has_key"]) == ("openai", False)
        assert (await _run_started(client))["model"] == "gpt-4.1-mini"


@pytest.mark.requirement("AGENT-LOOP-051.S1")
def test_budget_limits_are_applied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_MAX_ITERATIONS="3")
    monkeypatch.delenv("TIMBER_MAX_TOOL_CALLS", raising=False)
    captured = _capture_runner(monkeypatch)
    create_default_app()
    assert captured["budget"]() == Budget(max_iterations=3)  # read live per run


@pytest.mark.requirement("AGENT-LOOP-051.S2")
@pytest.mark.parametrize("bad", ["abc", "0"])
def test_invalid_budget_value_fails_startup(
    bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_MAX_TOOL_CALLS=bad, OPENAI_API_KEY=KEY)
    with pytest.raises(ValueError, match="TIMBER_MAX_TOOL_CALLS") as error:
        create_default_app()
    assert KEY not in str(error.value)
    assert f"'{bad}'" not in str(error.value)


@pytest.mark.requirement("AGENT-LOOP-052.S1")
def test_unknown_switch_value_fails_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_VERIFY="maybe")
    with pytest.raises(ValueError, match="TIMBER_VERIFY") as error:
        create_default_app()
    assert "maybe" not in str(error.value)


@pytest.mark.requirement("AGENT-LOOP-052.S2")
def test_switch_values_are_case_insensitive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_VERIFY="OFF", TIMBER_WARMUP="Off")
    captured = _capture_runner(monkeypatch)
    started: list = []

    class Recorder:
        def __init__(self, *args, **kwargs) -> None:
            started.append(kwargs)

        def start(self) -> None:
            started.append("start")

    monkeypatch.setattr(src.app, "threading", SimpleNamespace(Thread=Recorder))
    create_default_app()
    assert captured["gate"] is None
    assert started == []


@pytest.mark.requirement("AGENT-LOOP-053.S1")
@pytest.mark.anyio
async def test_anthropic_default_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_PROVIDER="anthropic")
    monkeypatch.delenv("TIMBER_MODEL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    async with client_for(create_default_app()) as client:
        assert (await _run_started(client))["model"] == "claude-sonnet-5-5"


@pytest.mark.requirement("AGENT-LOOP-053.S2")
@pytest.mark.anyio
async def test_openai_default_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_PROVIDER="openai")
    monkeypatch.delenv("TIMBER_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    async with client_for(create_default_app()) as client:
        assert (await _run_started(client))["model"] == "gpt-4.1-mini"


@pytest.mark.requirement("AGENT-LOOP-053.S3")
@pytest.mark.anyio
async def test_timber_model_overrides_the_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, TIMBER_PROVIDER="openai", TIMBER_MODEL="gpt-4.1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    async with client_for(create_default_app()) as client:
        assert (await _run_started(client))["model"] == "gpt-4.1"


@pytest.mark.requirement("AGENT-LOOP-054.S1")
def test_bad_setting_next_to_a_key_does_not_leak_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, OPENAI_API_KEY=KEY, TIMBER_MAX_ITERATIONS="-1")
    with pytest.raises(ValueError, match="TIMBER_MAX_ITERATIONS") as error:
        create_default_app()
    assert KEY not in str(error.value)
