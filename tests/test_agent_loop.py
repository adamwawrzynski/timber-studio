import pytest

from src.agent.loop import run_agent
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool
from src.agent.types import ToolCall
from tests.agent_fakes import FakeProvider, NoInput, turn


def _tool() -> Tool:
    return Tool(
        name="get_project_summary",
        description="summary",
        input_model=NoInput,
        run=lambda args, ctx: {"parts": 0},
    )


async def _run(
    provider: FakeProvider, emit: EventRecorder, tools: list[Tool] | None = None
):
    return await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="hi",
        provider=provider,
        tools=tools if tools is not None else [_tool()],
        project=InMemoryProjectState(),
        emit=emit,
    )


@pytest.mark.requirement("AGENT-LOOP-001.S1")
@pytest.mark.anyio
async def test_text_only_run_completes() -> None:
    emit = EventRecorder()
    provider = FakeProvider([turn("Hello there")], chunks=[["Hello ", "there"]])
    result = await _run(provider, emit)
    assert emit.types == [
        "assistant.delta",
        "assistant.delta",
        "assistant.message",
        "run.finished",
    ]
    final = emit.events[-1][1]
    assert final["status"] == "completed"
    assert final["usage"]["iterations"] == 1
    assert final["usage"]["tool_calls"] == 0
    assert result.status == "completed"


@pytest.mark.requirement("AGENT-LOOP-001.S2")
@pytest.mark.anyio
async def test_provider_failure_yields_one_terminal_event() -> None:
    emit = EventRecorder()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "get_project_summary", {})), RuntimeError("boom")]
    )
    result = await _run(provider, emit)
    finished = [p for t, p in emit.events if t == "run.finished"]
    assert len(finished) == 1
    assert emit.types[-1] == "run.finished"
    assert finished[0]["status"] == "failed"
    assert finished[0]["error"] == "RuntimeError"
    assert result.status == "failed"


@pytest.mark.requirement("AGENT-LOOP-010.S1")
@pytest.mark.anyio
async def test_provider_error_message_is_not_leaked() -> None:
    emit = EventRecorder()
    await _run(FakeProvider([ValueError("bad key sk-secret-key")]), emit)
    assert "sk-secret-key" not in repr(emit.events)
    assert emit.events[-1][1]["error"] == "ValueError"


@pytest.mark.requirement("AGENT-LOOP-002.S1")
@pytest.mark.anyio
async def test_tool_call_is_bracketed_by_started_and_finished() -> None:
    emit = EventRecorder()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "get_project_summary", {})), turn("done")]
    )
    await _run(provider, emit)
    assert emit.types[:2] == ["step.started", "step.finished"]
    started, finished = emit.events[0][1], emit.events[1][1]
    assert started["kind"] == "tool"
    assert started["name"] == "get_project_summary"
    assert (
        started["phase"] == "design"
    )  # AGENT-LOOP-100: this test tool has no phase hint
    assert started["step_id"] == finished["step_id"] == "step-1"
    assert finished["status"] == "ok"
    assert finished["output"] == {"parts": 0}
    assert finished["duration_ms"] >= 0


@pytest.mark.requirement("AGENT-LOOP-002.S2")
@pytest.mark.anyio
async def test_observation_reaches_next_provider_turn() -> None:
    emit = EventRecorder()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "get_project_summary", {})), turn("done")]
    )
    await _run(provider, emit)
    second_call = provider.calls[1]
    result = second_call[-1].tool_results[0]
    assert result.call_id == "c1"
    assert result.output == {"parts": 0}


@pytest.mark.anyio
async def test_ask_user_step_has_kind_ask() -> None:
    emit = EventRecorder()
    ask = Tool("ask_user", "ask", NoInput, lambda args, ctx: {"answer": "oak"})
    provider = FakeProvider([turn("", ToolCall("c1", "ask_user", {})), turn("done")])
    await _run(provider, emit, [ask])
    assert emit.events[0][1]["kind"] == "ask"
