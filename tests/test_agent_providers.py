import sys
from types import SimpleNamespace
from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.providers.anthropic import AnthropicProvider
from src.agent.providers.base import ProviderUnavailable
from src.agent.providers.scripted import ScriptedProvider
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import (
    AssistantTurn,
    ChatMessage,
    ToolCall,
    ToolResult,
    ToolSpec,
)


async def _plant_stand() -> EventRecorder:
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="Design a plant stand",
        provider=ScriptedProvider.plant_stand(),
        tools=default_tools(),
        project=InMemoryProjectState(),
        emit=emit,
    )
    return emit


@pytest.mark.requirement("AGENT-LOOP-008.S1")
@pytest.mark.anyio
async def test_plant_stand_scenario() -> None:
    emit = await _plant_stand()
    numbers = [p["number"] for t, p in emit.events if t == "revision.created"]
    assert len(numbers) >= 4
    assert numbers == sorted(numbers)
    last_message = [p for t, p in emit.events if t == "assistant.message"][-1]
    assert f"{len(numbers)} parts" in last_message["text"]
    assert emit.events[-1][1]["status"] == "completed"


@pytest.mark.requirement("AGENT-LOOP-008.S2")
@pytest.mark.anyio
async def test_scripted_replay_is_deterministic() -> None:
    def normalized(emit: EventRecorder) -> list[tuple[str, dict[str, Any]]]:
        return [
            (t, {k: v for k, v in p.items() if k != "duration_ms"})
            for t, p in emit.events
        ]

    first, second = await _plant_stand(), await _plant_stand()
    assert normalized(first) == normalized(second)
    assert first.events[0][0] == "assistant.delta"
    call_ids = [p["step_id"] for t, p in first.events if t == "step.started"]
    assert call_ids[:2] == ["step-1", "step-2"]


class StubMessages:
    def __init__(self, response: SimpleNamespace) -> None:
        self.response = response
        self.requests: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return self.response


@pytest.mark.requirement("AGENT-LOOP-009.S1")
@pytest.mark.anyio
async def test_anthropic_maps_response_and_request() -> None:
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="Adding a leg."),
            SimpleNamespace(
                type="tool_use", id="toolu_1", name="add_part", input={"name": "Leg"}
            ),
        ],
        usage=SimpleNamespace(input_tokens=11, output_tokens=7),
    )
    messages = StubMessages(response)
    provider = AnthropicProvider(client=SimpleNamespace(messages=messages), model="m")
    chunks: list[str] = []
    history = [
        ChatMessage("user", "build"),
        ChatMessage(
            "tool", tool_results=[ToolResult("toolu_0", {"ok": True}, is_error=False)]
        ),
    ]
    turn = await provider.complete(
        history, [ToolSpec("add_part", "d", {"type": "object"})], chunks.append
    )
    assert turn.text == "Adding a leg."
    assert chunks == ["Adding a leg."]
    assert [(c.id, c.name, c.input) for c in turn.tool_calls] == [
        ("toolu_1", "add_part", {"name": "Leg"})
    ]
    assert (turn.usage.input_tokens, turn.usage.output_tokens) == (11, 7)
    request = messages.requests[0]
    assert request["model"] == "m"
    assert request["tools"] == [
        {
            "name": "add_part",
            "description": "d",
            "input_schema": {"type": "object"},
            "cache_control": {"type": "ephemeral"},
        }
    ]
    tool_result = request["messages"][1]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert tool_result["tool_use_id"] == "toolu_0"
    assert tool_result["is_error"] is False


@pytest.mark.requirement("AGENT-LOOP-009.S2")
def test_anthropic_without_key_fails_early(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ProviderUnavailable) as excinfo:
        AnthropicProvider()
    assert "sk-" not in str(excinfo.value)


def _stub(text: str = "ok") -> StubMessages:
    blocks = [SimpleNamespace(type="text", text=text)] if text else []
    return StubMessages(
        SimpleNamespace(
            content=blocks, usage=SimpleNamespace(input_tokens=1, output_tokens=1)
        )
    )


@pytest.mark.requirement("AGENT-LOOP-033.S1")
@pytest.mark.anyio
async def test_injected_client_needs_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    messages = _stub()
    turn = await AnthropicProvider(client=SimpleNamespace(messages=messages)).complete(
        [ChatMessage("user", "hi")], []
    )
    assert turn.text == "ok" and len(messages.requests) == 1


@pytest.mark.requirement("AGENT-LOOP-033.S2")
def test_missing_package_fails_with_provider_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(
        sys.modules, "anthropic", None
    )  # makes `import anthropic` raise
    with pytest.raises(ProviderUnavailable) as excinfo:
        AnthropicProvider(api_key="sk-secret-key")
    assert "sk-secret-key" not in str(excinfo.value)


@pytest.mark.requirement("AGENT-LOOP-034.S1")
@pytest.mark.anyio
async def test_system_prompt_is_optional() -> None:
    with_system, without = _stub(), _stub()
    history = [ChatMessage("user", "hi")]
    await AnthropicProvider(
        client=SimpleNamespace(messages=with_system), system="Be brief"
    ).complete(history, [])
    await AnthropicProvider(client=SimpleNamespace(messages=without)).complete(
        history, []
    )
    assert with_system.requests[0]["system"] == [
        {"type": "text", "text": "Be brief", "cache_control": {"type": "ephemeral"}}
    ]
    assert "system" not in without.requests[0]


@pytest.mark.requirement("AGENT-LOOP-034.S2")
@pytest.mark.anyio
async def test_user_and_empty_text_assistant_messages() -> None:
    messages = _stub()
    history = [
        ChatMessage("user", "build"),
        ChatMessage("assistant", "", [ToolCall("t1", "add_part", {"name": "Leg"})]),
    ]
    await AnthropicProvider(client=SimpleNamespace(messages=messages)).complete(
        history, []
    )
    user, assistant = messages.requests[0]["messages"]
    assert user == {"role": "user", "content": "build"}  # only the newest is marked
    assert assistant["content"] == [
        {
            "type": "tool_use",
            "id": "t1",
            "name": "add_part",
            "input": {"name": "Leg"},
            "cache_control": {"type": "ephemeral"},
        }
    ]


@pytest.mark.requirement("AGENT-LOOP-034.S3")
@pytest.mark.anyio
async def test_one_delta_per_turn() -> None:
    chunks: list[str] = []
    provider = AnthropicProvider(client=SimpleNamespace(messages=_stub("whole text")))
    await provider.complete([ChatMessage("user", "hi")], [], chunks.append)
    assert chunks == ["whole text"]
    empty = AnthropicProvider(client=SimpleNamespace(messages=_stub("")))
    await empty.complete([ChatMessage("user", "hi")], [], chunks.append)
    assert chunks == ["whole text"]


@pytest.mark.requirement("AGENT-LOOP-035.S1")
@pytest.mark.anyio
async def test_exhausted_script_answers_done() -> None:
    provider = ScriptedProvider([AssistantTurn("first")])
    await provider.complete([], [])
    turn = await provider.complete([], [])
    assert (turn.text, turn.tool_calls) == ("Done.", [])


@pytest.mark.requirement("AGENT-LOOP-035.S2")
@pytest.mark.anyio
async def test_callable_turn_sees_the_history() -> None:
    provider = ScriptedProvider([lambda msgs: AssistantTurn(f"saw {len(msgs)}")])
    turn = await provider.complete(
        [ChatMessage("user", "a"), ChatMessage("user", "b")], []
    )
    assert "2" in turn.text
