"""ask_user waits for an answer without spending budget; the answer endpoint (AGENT-LOOP-082, BACKEND-API-045)."""

import asyncio
from pathlib import Path

import pytest

from src.agent.loop import run_agent
from src.agent.questions import QuestionBroker, ask_user_tool
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from tests.agent_fakes import FakeProvider, turn
from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio

QUESTION = {"question": "Oak or pine?", "options": ["Oak", "Pine"]}


def start(
    broker: QuestionBroker, provider: FakeProvider, timeout_s: float = 5
) -> tuple[asyncio.Task, EventRecorder]:
    emit = EventRecorder()
    task = asyncio.ensure_future(
        run_agent(
            run_id="r1",
            project_id="p1",
            user_message="table",
            provider=provider,
            tools=[ask_user_tool(broker, timeout_s)],
            project=InMemoryProjectState(),
            emit=emit,
        )
    )
    return task, emit


async def until_waiting(broker: QuestionBroker) -> None:
    for _ in range(200):
        if broker.is_waiting("r1"):
            return
        await asyncio.sleep(0.005)
    raise AssertionError("the question never started waiting")


@pytest.mark.requirement("AGENT-LOOP-082.S1")
async def test_the_run_waits_then_continues_with_the_answer() -> None:
    broker = QuestionBroker()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "ask_user", QUESTION)), turn("ok")]
    )
    task, emit = start(broker, provider)
    await until_waiting(broker)
    assert (
        emit.types == ["step.started"] and len(provider.calls) == 1
    )  # no provider call while waiting
    assert emit.events[0][1]["input"] == QUESTION
    assert broker.answer("r1", "oak") is True
    result = await task
    finished = emit.events[1][1]
    assert finished["status"] == "ok" and finished["output"] == {"answer": "oak"}
    assert provider.calls[1][-1].tool_results[0].output == {"answer": "oak"}
    usage = emit.events[-1][1]["usage"]
    assert (usage["iterations"], usage["tool_calls"]) == (2, 1)
    assert result.status == "completed"


@pytest.mark.requirement("AGENT-LOOP-082.S2")
async def test_cancel_while_waiting_ends_the_run_cancelled() -> None:
    broker = QuestionBroker()
    task, emit = start(
        broker, FakeProvider([turn("", ToolCall("c1", "ask_user", QUESTION))])
    )
    await until_waiting(broker)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (
        emit.events[1][1]["status"] == "error"
        and emit.events[1][1]["error"] == "cancelled"
    )
    assert (
        emit.events[-1][0] == "run.finished"
        and emit.events[-1][1]["status"] == "cancelled"
    )
    assert not broker.is_waiting("r1")


@pytest.mark.requirement("AGENT-LOOP-082.S3")
async def test_no_answer_in_time_is_an_observation() -> None:
    broker = QuestionBroker()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "ask_user", QUESTION)), turn("moving on")]
    )
    task, emit = start(broker, provider, timeout_s=0.05)
    result = await task
    finished = emit.events[1][1]
    assert (
        finished["status"] == "error" and finished["error"] == "no answer was received"
    )
    assert result.status == "completed" and len(provider.calls) == 2


@pytest.mark.requirement("BACKEND-API-045.S1")
async def test_the_answer_reaches_the_waiting_question(tmp_path: Path) -> None:
    broker = QuestionBroker()
    app = make_app(tmp_path, questions=broker)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = app.state.store.create_run(pid)
        waiting = asyncio.ensure_future(broker.wait(run_id))
        await asyncio.sleep(0.01)
        response = await client.post(
            f"/api/runs/{run_id}/answer", json={"answer": "oak"}
        )
        assert response.status_code == 202
        assert await waiting == "oak"


@pytest.mark.requirement("BACKEND-API-045.S2")
async def test_nothing_waiting_unknown_run_and_bad_body(tmp_path: Path) -> None:
    app = make_app(tmp_path, questions=QuestionBroker())
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = app.state.store.create_run(pid)
        idle = await client.post(f"/api/runs/{run_id}/answer", json={"answer": "x"})
        unknown = await client.post("/api/runs/nope/answer", json={"answer": "x"})
        blank = await client.post(f"/api/runs/{run_id}/answer", json={"answer": "   "})
        long = await client.post(
            f"/api/runs/{run_id}/answer", json={"answer": "x" * 2001}
        )
    assert (
        idle.status_code,
        unknown.status_code,
        blank.status_code,
        long.status_code,
    ) == (409, 404, 422, 422)
