import os
from types import SimpleNamespace
from typing import Any

import pytest

from src.agent.providers.base import ProviderUnavailable
from src.agent.providers.openai import OpenAIProvider
from src.agent.types import ChatMessage, ToolCall, ToolResult, ToolSpec


class StubCompletions:
    def __init__(self, message: SimpleNamespace) -> None:
        self.message = message
        self.requests: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=self.message)],
            usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7),
        )


def _provider(message: SimpleNamespace) -> tuple[OpenAIProvider, StubCompletions]:
    completions = StubCompletions(message)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return OpenAIProvider(client=client, model="m"), completions


def _call(arguments: str) -> SimpleNamespace:
    return SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name="add_part", arguments=arguments),
    )


@pytest.mark.anyio
async def test_openai_sends_reasoning_effort_only_when_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TIMBER_REASONING_EFFORT", raising=False)
    message = SimpleNamespace(content="ok", tool_calls=[])
    provider, completions = _provider(message)
    await provider.complete([ChatMessage("user", "hi")], [])
    assert "reasoning_effort" not in completions.requests[0]
    monkeypatch.setenv("TIMBER_REASONING_EFFORT", "none")
    provider, completions = _provider(message)
    await provider.complete([ChatMessage("user", "hi")], [])
    assert completions.requests[0]["reasoning_effort"] == "none"


@pytest.mark.requirement("AGENT-LOOP-020.S1")
@pytest.mark.anyio
async def test_openai_maps_response_and_request() -> None:
    provider, completions = _provider(
        SimpleNamespace(content="Adding a leg.", tool_calls=[_call('{"name": "Leg"}')])
    )
    chunks: list[str] = []
    history = [
        ChatMessage("user", "build"),
        ChatMessage("assistant", tool_calls=[ToolCall("call_0", "add_part", {"n": 1})]),
        ChatMessage("tool", tool_results=[ToolResult("call_0", {"ok": True})]),
    ]
    turn = await provider.complete(
        history, [ToolSpec("add_part", "d", {"type": "object"})], chunks.append
    )
    assert turn.text == "Adding a leg."
    assert chunks == ["Adding a leg."]
    assert [(c.id, c.name, c.input) for c in turn.tool_calls] == [
        ("call_1", "add_part", {"name": "Leg"})
    ]
    assert (turn.usage.input_tokens, turn.usage.output_tokens) == (11, 7)
    request = completions.requests[0]
    assert request["model"] == "m"
    assert request["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "add_part",
                "description": "d",
                "parameters": {"type": "object"},
            },
        }
    ]
    user, assistant, tool = request["messages"]
    assert user == {"role": "user", "content": "build"}
    assert assistant["tool_calls"] == [
        {
            "id": "call_0",
            "type": "function",
            "function": {"name": "add_part", "arguments": '{"n": 1}'},
        }
    ]
    assert tool == {"role": "tool", "tool_call_id": "call_0", "content": '{"ok": true}'}


@pytest.mark.requirement("AGENT-LOOP-020.S2")
@pytest.mark.anyio
async def test_openai_invalid_arguments_become_empty_input() -> None:
    provider, _ = _provider(SimpleNamespace(content=None, tool_calls=[_call("{oops")]))
    turn = await provider.complete([ChatMessage("user", "x")], [])
    assert turn.text == ""
    assert [(c.id, c.input) for c in turn.tool_calls] == [("call_1", {})]


@pytest.mark.requirement("AGENT-LOOP-020.S3")
def test_openai_without_key_fails_early(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ProviderUnavailable) as excinfo:
        OpenAIProvider()
    assert "sk-" not in str(excinfo.value)


@pytest.mark.integration
@pytest.mark.anyio
@pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"), reason="OPENAI_API_KEY not set"
)
async def test_openai_live_smoke() -> None:
    turn = await OpenAIProvider().complete([ChatMessage("user", "Say hi.")], [])
    assert turn.text
