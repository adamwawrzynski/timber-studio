from typing import Any

import pytest

from src.agent.loop import run_agent
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool, ToolContext
from src.agent.types import ToolCall
from tests.agent_fakes import FakeProvider, NoInput, turn

CALL = ToolCall("c1", "get_project_summary", {})


async def _run(provider: FakeProvider, tool: Tool | None = None) -> EventRecorder:
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="hi",
        provider=provider,
        tools=[tool or Tool("get_project_summary", "x", NoInput, lambda a, c: {})],
        project=InMemoryProjectState(),
        emit=emit,
    )
    return emit


def _of(emit: EventRecorder, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in emit.events if t == kind]


@pytest.mark.requirement("AGENT-LOOP-031.S1")
@pytest.mark.anyio
async def test_text_without_streaming_becomes_one_delta() -> None:
    emit = await _run(FakeProvider([turn("Hello there")]))  # never calls on_text
    (delta,) = _of(emit, "assistant.delta")
    (message,) = _of(emit, "assistant.message")
    assert delta["text"] == message["text"] == "Hello there"
    assert delta["message_id"] == message["message_id"]
    assert emit.types.index("assistant.delta") < emit.types.index("assistant.message")


@pytest.mark.requirement("AGENT-LOOP-031.S2")
@pytest.mark.anyio
async def test_empty_text_emits_nothing_and_keeps_message_ids_dense() -> None:
    emit = await _run(FakeProvider([turn("", CALL), turn("done")]))
    (message,) = _of(emit, "assistant.message")
    assert message["message_id"] == "msg-1"
    assert len(_of(emit, "assistant.delta")) == 1


@pytest.mark.requirement("AGENT-LOOP-032.S1")
@pytest.mark.anyio
async def test_async_tool_is_awaited() -> None:
    async def run(args: NoInput, ctx: ToolContext) -> dict[str, Any]:
        return {"ok": True}

    emit = await _run(
        FakeProvider([turn("", CALL), turn("done")]),
        Tool("get_project_summary", "x", NoInput, run),
    )
    (finished,) = _of(emit, "step.finished")
    assert (finished["status"], finished["output"]) == ("ok", {"ok": True})


@pytest.mark.requirement("AGENT-LOOP-032.S2")
@pytest.mark.anyio
async def test_empty_exception_message_falls_back_to_class_name() -> None:
    def run(args: NoInput, ctx: ToolContext) -> dict[str, Any]:
        raise RuntimeError

    provider = FakeProvider([turn("", CALL), turn("done")])
    emit = await _run(provider, Tool("get_project_summary", "x", NoInput, run))
    (finished,) = _of(emit, "step.finished")
    assert (finished["status"], finished["error"]) == ("error", "RuntimeError")
    assert provider.calls[1][-1].tool_results[0].output == {"error": "RuntimeError"}
