from types import SimpleNamespace
from typing import Any

import pytest

from src.agent.context import trim_history
from src.agent.loop import run_agent
from src.agent.providers.anthropic import AnthropicProvider
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool
from src.agent.types import (
    AssistantTurn,
    Budget,
    ChatMessage,
    ToolCall,
    ToolResult,
    ToolSpec,
    Usage,
)
from tests.agent_fakes import FakeProvider, NoInput


def _history(rounds: int) -> list[ChatMessage]:
    messages = [ChatMessage("user", "task")]
    for i in range(rounds):
        call = ToolCall(f"c{i}", "get_project_summary", {})
        messages.append(ChatMessage("assistant", f"step {i}", [call]))
        messages.append(
            ChatMessage(
                "tool",
                tool_results=[
                    ToolResult(f"c{i}", {"summary": f"s{i}", "big": "x" * 99})
                ],
            )
        )
    return messages


def test_trim_keeps_structure_and_the_last_turns() -> None:
    messages = _history(5)
    assert trim_history(messages, keep_turns=2)
    outputs = [r.output for m in messages for r in m.tool_results]
    assert [o.get("elided", False) for o in outputs] == [True, True, True, False, False]
    assert outputs[0]["summary"] == "s0" and "big" not in outputs[0]
    assert [r.call_id for m in messages for r in m.tool_results] == [
        f"c{i}" for i in range(5)
    ]
    assert messages[0].text == "task"


def test_trim_is_idempotent_and_ignores_short_histories() -> None:
    messages = _history(5)
    trim_history(messages, keep_turns=2)
    assert not trim_history(messages, keep_turns=2)
    assert not trim_history(_history(2), keep_turns=2)


def _tools() -> list[Tool]:
    return [
        Tool(
            "get_project_summary",
            "x",
            NoInput,
            lambda a, c: {"summary": "ok", "big": "y" * 50},
        )
    ]


async def _run(provider: FakeProvider, **budget: int) -> None:
    await run_agent(
        run_id="r",
        project_id="p",
        user_message="hi",
        provider=provider,
        tools=_tools(),
        project=InMemoryProjectState(),
        emit=EventRecorder(),
        budget=Budget(max_iterations=20, **budget),
    )


def _calls(n: int, tokens: int = 10) -> list[AssistantTurn]:
    turns = [
        AssistantTurn(
            "", [ToolCall(f"c{i}", "get_project_summary", {})], Usage(tokens, 1)
        )
        for i in range(n)
    ]
    return [*turns, AssistantTurn("done", [], Usage(tokens, 1))]


def _elided(call: list[ChatMessage]) -> int:
    return sum(bool(r.output.get("elided")) for m in call for r in m.tool_results)


@pytest.mark.anyio
async def test_loop_trims_after_max_context_turns_then_leaves_the_prefix_alone() -> (
    None
):
    provider = FakeProvider(_calls(8))
    await _run(provider, max_context_turns=4)
    counts = [_elided(c) for c in provider.calls]
    # untouched for 4 calls, trimmed once on the 5th, then the prefix is stable until the next limit
    assert counts[:4] == [0, 0, 0, 0]
    assert counts[4] == 2 and counts[5:8] == [2, 2, 2]


@pytest.mark.anyio
async def test_loop_trims_when_the_prompt_reaches_max_context_tokens() -> None:
    provider = FakeProvider(_calls(5, tokens=5000))
    await _run(provider, max_context_turns=50, max_context_tokens=4000)
    # the first calls have nothing older than the kept tail; the 4th is the first with a result to stub
    assert [_elided(c) for c in provider.calls][:4] == [0, 0, 0, 1]


@pytest.mark.anyio
async def test_default_budget_never_trims_within_the_default_iterations() -> None:
    provider = FakeProvider(_calls(7))
    await _run(provider)
    assert all(_elided(c) == 0 for c in provider.calls)


def _anthropic_request(
    system: str | None, tools: list[ToolSpec], messages: list[ChatMessage]
) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    async def create(**request: Any) -> Any:
        seen.update(request)
        usage = SimpleNamespace(
            input_tokens=5,
            output_tokens=1,
            cache_creation_input_tokens=100,
            cache_read_input_tokens=1000,
        )
        return SimpleNamespace(content=[], usage=usage)

    import asyncio

    provider = AnthropicProvider(
        client=SimpleNamespace(messages=SimpleNamespace(create=create)), system=system
    )
    turn = asyncio.run(provider.complete(messages, tools))
    seen["input_tokens"] = turn.usage.input_tokens
    return seen


def test_anthropic_marks_tools_system_and_last_message_for_caching() -> None:
    specs = [ToolSpec("a", "A", {}), ToolSpec("b", "B", {})]
    request = _anthropic_request("be brief", specs, _history(1))
    mark = {"type": "ephemeral"}
    assert "cache_control" not in request["tools"][0]
    assert request["tools"][-1]["cache_control"] == mark
    assert request["system"] == [
        {"type": "text", "text": "be brief", "cache_control": mark}
    ]
    assert request["messages"][-1]["content"][-1]["cache_control"] == mark
    assert sum("cache_control" in str(m) for m in request["messages"]) == 1
    assert (
        request["input_tokens"] == 1105
    )  # cached tokens count towards the prompt size


def test_anthropic_caches_a_plain_text_first_message_and_works_without_system_or_tools() -> (
    None
):
    request = _anthropic_request(None, [], [ChatMessage("user", "hi")])
    assert request["messages"][0]["content"] == [
        {"type": "text", "text": "hi", "cache_control": {"type": "ephemeral"}}
    ]
    assert "system" not in request and request["tools"] == []
