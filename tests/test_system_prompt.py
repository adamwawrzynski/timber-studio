from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import src.app as app_module
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.providers.openai import OpenAIProvider
from src.agent.providers.scripted import ScriptedProvider
from src.agent.types import ChatMessage

TEXT = SYSTEM_PROMPT.lower()


class _Completions:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=[]))
            ],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
        )


async def _openai_request(system: str | None) -> dict[str, Any]:
    completions = _Completions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    provider = OpenAIProvider(client=client, system=system)
    await provider.complete([ChatMessage("user", "hi")], [])
    return completions.requests[0]


@pytest.mark.requirement("AGENT-LOOP-040.S1")
@pytest.mark.anyio
async def test_openai_system_prompt_leads_the_request() -> None:
    request = await _openai_request("Be brief")
    assert request["messages"] == [
        {"role": "system", "content": "Be brief"},
        {"role": "user", "content": "hi"},
    ]


@pytest.mark.requirement("AGENT-LOOP-040.S2")
@pytest.mark.anyio
async def test_openai_without_system_sends_no_system_message() -> None:
    request = await _openai_request(None)
    assert [m["role"] for m in request["messages"]] == ["user"]


def _factory_for(provider: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    """Create the default app and return the provider factory it gave the runner."""
    captured: dict[str, Any] = {}

    def fake_runner(factory: Any, tools: Any, **_: Any) -> Any:
        captured["factory"] = factory

        async def runner(*_args: Any, **_kwargs: Any) -> None:
            return None

        return runner

    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", provider)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-a")
    monkeypatch.setenv("OPENAI_API_KEY", "test-o")
    monkeypatch.setattr(app_module, "make_runner", fake_runner)
    app_module.create_default_app()
    return captured["factory"]


class _Recorder:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


@pytest.mark.requirement("AGENT-LOOP-041.S1")
def test_default_app_gives_anthropic_the_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app_module, "AnthropicProvider", _Recorder)
    built = _factory_for("anthropic", monkeypatch, tmp_path)()
    assert built.kwargs["system"] == SYSTEM_PROMPT


@pytest.mark.requirement("AGENT-LOOP-041.S2")
def test_default_app_gives_openai_the_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app_module, "OpenAIProvider", _Recorder)
    built = _factory_for("openai", monkeypatch, tmp_path)()
    assert built.kwargs["system"] == SYSTEM_PROMPT


@pytest.mark.requirement("AGENT-LOOP-041.S3")
def test_default_app_scripted_provider_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built = _factory_for("scripted", monkeypatch, tmp_path)()
    assert isinstance(built, ScriptedProvider)


@pytest.mark.requirement("AGENT-LOOP-042.S1")
def test_prompt_states_coordinates_and_units() -> None:
    for phrase in (
        "millimetres",
        "y axis points up",
        "y = 0",
        "centre of the part",
    ):
        assert phrase in TEXT


@pytest.mark.requirement("AGENT-LOOP-042.S2")
def test_prompt_states_shapes_editing_and_locks() -> None:
    for phrase in (
        "box, cylinder or tapered_leg",
        "approximate",
        "move_part",
        "resize_part",
        "rename_part",
        "set_material",
        "duplicate_part",
        "add_joint",
        "locked parts cannot be changed",
        "instead of describing",
    ):
        assert phrase in TEXT


@pytest.mark.requirement("AGENT-LOOP-043.S1")
def test_prompt_states_verification_discipline() -> None:
    for phrase in (
        "overlap",
        "verify_design",
        "repair",
        "only if the last verify_design returned pass",
        "not evaluated",
    ):
        assert phrase in TEXT


@pytest.mark.requirement("AGENT-LOOP-043.S2")
def test_prompt_states_communication_rules() -> None:
    for phrase in (
        "assess_readiness",
        "ask_user",
        "instead of assuming",
        "after the user skips",
        "inferred",
        "language the user writes in",
        "concrete and calm",
        "no enthusiasm",
    ):
        assert phrase in TEXT
