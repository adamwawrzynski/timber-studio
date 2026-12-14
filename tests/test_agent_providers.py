from types import SimpleNamespace
from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.providers.anthropic import AnthropicProvider
from src.agent.providers.base import ProviderUnavailable
from src.agent.providers.scripted import ScriptedProvider
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ChatMessage, ToolResult, ToolSpec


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
        {"name": "add_part", "description": "d", "input_schema": {"type": "object"}}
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
