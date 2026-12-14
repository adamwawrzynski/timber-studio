import asyncio
from typing import Any

import pytest
from pydantic import BaseModel, Field

from src.agent.loop import run_agent
from src.agent.ports import NewPart
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool, ToolContext
from src.agent.types import Budget, ToolCall
from tests.agent_fakes import FakeProvider, NoInput, turn


def _noop(name: str = "get_project_summary") -> Tool:
    return Tool(name, "noop", NoInput, lambda args, ctx: {"ok": True})


def _call(
    call_id: str = "c1", name: str = "get_project_summary", **inp: Any
) -> ToolCall:
    return ToolCall(call_id, name, inp)


async def _run(provider, emit, tools=None, project=None, **kw):
    return await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="hi",
        provider=provider,
        tools=tools if tools is not None else [_noop()],
        project=project or InMemoryProjectState(),
        emit=emit,
        **kw,
    )


def _steps(emit: EventRecorder, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in emit.events if t == kind]


@pytest.mark.requirement("AGENT-LOOP-003.S1")
@pytest.mark.anyio
async def test_unknown_tool_is_an_error_observation() -> None:
    emit = EventRecorder()
    provider = FakeProvider([turn("", _call(name="nope")), turn("done")])
    result = await _run(provider, emit)
    assert emit.types[:2] == ["step.started", "step.finished"]
    finished = _steps(emit, "step.finished")[0]
    assert finished["status"] == "error"
    assert finished["error"]
    observation = provider.calls[1][-1].tool_results[0]
    assert observation.is_error
    assert observation.call_id == "c1"
    assert result.status == "completed"


class _AddPartInput(BaseModel):
    size: float = Field(gt=0)


@pytest.mark.requirement("AGENT-LOOP-003.S2")
@pytest.mark.anyio
async def test_invalid_input_changes_nothing() -> None:
    project = InMemoryProjectState()

    def add_part(args: _AddPartInput, ctx: ToolContext) -> dict[str, Any]:
        part, rev = ctx.project.add_part(
            NewPart(
                name="x",
                size_mm=[args.size] * 3,
                position_mm=[0, 0, 0],
                material="oak",
                color="#aabbcc",
            ),
            run_id=ctx.run_id,
            summary="add",
        )
        ctx.revision = rev
        return {"part_id": part.id}

    emit = EventRecorder()
    provider = FakeProvider([turn("", _call(name="add_part", size=-5)), turn("done")])
    await _run(
        provider,
        emit,
        tools=[Tool("add_part", "add", _AddPartInput, add_part)],
        project=project,
    )
    finished = _steps(emit, "step.finished")[0]
    assert finished["status"] == "error"
    assert finished["error"]
    assert "revision.created" not in emit.types
    assert project.current_parts() == []


@pytest.mark.requirement("AGENT-LOOP-003.S3")
@pytest.mark.anyio
async def test_tool_exception_still_ends_with_single_run_finished() -> None:
    def boom(args: NoInput, ctx: ToolContext) -> dict[str, Any]:
        raise RuntimeError("kaput")

    emit = EventRecorder()
    provider = FakeProvider([turn("", _call()), turn("done")])
    result = await _run(
        provider, emit, tools=[Tool("get_project_summary", "x", NoInput, boom)]
    )
    assert _steps(emit, "step.finished")[0]["status"] == "error"
    assert emit.types.count("run.finished") == 1
    assert emit.types[-1] == "run.finished"
    assert result.status == "completed"


@pytest.mark.requirement("AGENT-LOOP-006.S1")
@pytest.mark.anyio
async def test_iteration_limit() -> None:
    emit = EventRecorder()
    provider = FakeProvider([turn("", _call(f"c{i}")) for i in range(5)])
    result = await _run(provider, emit, budget=Budget(max_iterations=3))
    assert len(provider.calls) == 3
    final = emit.events[-1][1]
    assert final["status"] == "budget_exceeded"
    assert final["usage"]["iterations"] == 3
    assert result.status == "budget_exceeded"


@pytest.mark.requirement("AGENT-LOOP-006.S2")
@pytest.mark.anyio
async def test_tool_call_limit() -> None:
    emit = EventRecorder()
    provider = FakeProvider(
        [turn("", _call("c1"), _call("c2"), _call("c3")), turn("never")]
    )
    await _run(provider, emit, budget=Budget(max_tool_calls=2))
    assert len(_steps(emit, "step.started")) == 2
    assert len(_steps(emit, "step.finished")) == 2
    assert len(provider.calls) == 1
    assert emit.events[-1][1]["status"] == "budget_exceeded"
    assert emit.events[-1][1]["usage"]["tool_calls"] == 2


@pytest.mark.requirement("AGENT-LOOP-007.S1")
@pytest.mark.anyio
async def test_cancel_between_tool_calls() -> None:
    flag = {"cancel": False}

    def first(args: NoInput, ctx: ToolContext) -> dict[str, Any]:
        flag["cancel"] = True
        return {}

    emit = EventRecorder()
    provider = FakeProvider([turn("", _call("c1"), _call("c2")), turn("never")])
    result = await _run(
        provider,
        emit,
        tools=[Tool("get_project_summary", "x", NoInput, first)],
        cancelled=lambda: flag["cancel"],
    )
    assert len(_steps(emit, "step.started")) == 1
    assert len(_steps(emit, "step.finished")) == 1
    assert emit.events[-1][1]["status"] == "cancelled"
    assert result.status == "cancelled"
    assert len(provider.calls) == 1


@pytest.mark.requirement("AGENT-LOOP-007.S2")
@pytest.mark.anyio
async def test_task_cancelled_mid_tool() -> None:
    entered = asyncio.Event()

    async def slow(args: NoInput, ctx: ToolContext) -> dict[str, Any]:
        entered.set()
        await asyncio.sleep(3600)
        return {}

    emit = EventRecorder()
    provider = FakeProvider([turn("", _call())])
    task = asyncio.ensure_future(
        _run(provider, emit, tools=[Tool("get_project_summary", "x", NoInput, slow)])
    )
    await asyncio.wait_for(entered.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    finished = _steps(emit, "step.finished")[0]
    assert finished["status"] == "error"
    assert finished["error"] == "cancelled"
    assert emit.types.count("run.finished") == 1
    assert emit.events[-1][1]["status"] == "cancelled"


@pytest.mark.requirement("AGENT-LOOP-005.S1")
@pytest.mark.anyio
async def test_deltas_concatenate_to_final_message() -> None:
    emit = EventRecorder()
    provider = FakeProvider(
        [turn("Hello big world")], chunks=[["Hello ", "big ", "world"]]
    )
    await _run(provider, emit)
    deltas = _steps(emit, "assistant.delta")
    message = _steps(emit, "assistant.message")[0]
    assert "".join(d["text"] for d in deltas) == "Hello big world"
    assert {d["message_id"] for d in deltas} == {message["message_id"]}


@pytest.mark.requirement("AGENT-LOOP-030.S1")
@pytest.mark.anyio
async def test_already_cancelled_never_calls_the_provider() -> None:
    emit = EventRecorder()
    provider = FakeProvider([turn("never")])
    result = await _run(provider, emit, cancelled=lambda: True)
    assert provider.calls == []
    assert emit.types == ["run.finished"]
    assert emit.events[0][1]["status"] == "cancelled"
    assert emit.events[0][1]["usage"]["iterations"] == 0
    assert result.status == "cancelled"


@pytest.mark.requirement("AGENT-LOOP-030.S2")
@pytest.mark.anyio
async def test_task_cancelled_while_awaiting_the_provider() -> None:
    entered = asyncio.Event()

    class Hanging:
        async def complete(self, messages, tool_specs, on_text=None):
            entered.set()
            await asyncio.sleep(3600)

    emit = EventRecorder()
    task = asyncio.ensure_future(_run(Hanging(), emit))
    await asyncio.wait_for(entered.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert emit.types == ["run.finished"]
    assert emit.events[0][1]["status"] == "cancelled"
