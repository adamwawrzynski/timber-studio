import asyncio
import json

import pytest
from pydantic import ValidationError

from src.api.app import create_app
from src.api.runs import RunContext, Settings
from tests.api_helpers import (
    client_for,
    finish,
    finishing_runner,
    make_app,
    new_project,
    post_run,
    say,
    step_started,
)

pytestmark = pytest.mark.anyio


async def run_to_end(app, client, runner_events=None):
    pid = await new_project(client)
    run_id = await post_run(client, pid)
    await app.state.manager.wait(run_id)
    return pid, run_id, app.state.store.list_events(run_id)


@pytest.mark.requirement("BACKEND-API-007.S1")
async def test_run_started_comes_first(tmp_path) -> None:
    app = make_app(tmp_path, finishing_runner(("assistant.message", say("Done"))))
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        (user_message,) = (await client.get(f"/api/projects/{pid}/messages")).json()[:1]
    events = app.state.store.list_events(run_id)
    assert [(e.seq, e.type) for e in events] == [
        (1, "run.started"),
        (2, "assistant.message"),
        (3, "run.finished"),
    ]
    started = events[0].payload.model_dump()
    assert started == {
        "user_message_id": user_message["id"],
        "provider": "scripted",
        "model": "scripted-1",
    }


@pytest.mark.requirement("BACKEND-API-007.S2")
async def test_event_is_persisted_before_it_is_published(tmp_path) -> None:
    gate = asyncio.Event()

    async def runner(ctx: RunContext) -> None:
        await gate.wait()
        ctx.emit("assistant.message", say())
        ctx.emit("run.finished", finish())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        queue = app.state.manager.subscribe(run_id)
        gate.set()
        event = await queue.get()
        stored = app.state.store.list_events(run_id)
        await app.state.manager.wait(run_id)
    assert event in stored and event.type == "assistant.message"


@pytest.mark.requirement("BACKEND-API-007.S3")
async def test_assistant_message_is_stored_in_chat(tmp_path) -> None:
    app = make_app(tmp_path, finishing_runner(("assistant.message", say("Done"))))
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        messages = (await client.get(f"/api/projects/{pid}/messages")).json()
    assert (messages[-1]["role"], messages[-1]["text"], messages[-1]["run_id"]) == (
        "assistant",
        "Done",
        run_id,
    )


@pytest.mark.requirement("BACKEND-API-007.S4")
async def test_invalid_emitted_event_raises_to_runner(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        for event_type, payload in [
            ("run.exploded", {}),
            ("step.finished", {"status": "ok"}),
        ]:
            with pytest.raises(ValidationError):
                ctx.emit(event_type, payload)
        ctx.emit("run.finished", finish())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        _, _, events = await run_to_end(app, client)
    assert [(e.seq, e.type) for e in events] == [
        (1, "run.started"),
        (2, "run.finished"),
    ]
    assert events[-1].payload.status == "completed"


def only_finish(events):
    return [e for e in events if e.type == "run.finished"]


@pytest.mark.requirement("BACKEND-API-008.S1")
async def test_runner_raises(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        raise RuntimeError("boom")

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid, _run_id, events = await run_to_end(app, client)
        again = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "again"}
        )
    assert [e.type for e in events] == ["run.started", "run.finished"]
    assert (
        events[-1].payload.status == "failed"
        and events[-1].payload.error == "RuntimeError"
    )
    assert all("boom" not in e.model_dump_json() for e in events)
    assert again.status_code == 202


@pytest.mark.requirement("BACKEND-API-008.S2")
async def test_runner_returns_without_finishing(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        ctx.emit("assistant.message", say())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        _, _, events = await run_to_end(app, client)
    assert (
        events[-1].payload.status == "failed"
        and "without finishing" in events[-1].payload.error
    )


@pytest.mark.requirement("BACKEND-API-008.S3")
async def test_open_steps_are_closed(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        ctx.emit("step.started", step_started("s1"))
        raise RuntimeError("boom")

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        _, _, events = await run_to_end(app, client)
    assert [e.type for e in events] == [
        "run.started",
        "step.started",
        "step.finished",
        "run.finished",
    ]
    closed = events[2].payload
    assert (closed.step_id, closed.status, closed.error, closed.output) == (
        "s1",
        "error",
        "closed by backend",
        {},
    )
    assert events[3].payload.usage.tool_calls == 1


@pytest.mark.requirement("BACKEND-API-008.S4")
async def test_no_runner_configured(tmp_path) -> None:
    app = make_app(tmp_path, runner=None)
    async with client_for(app) as client:
        _, _, events = await run_to_end(app, client)
    assert (
        events[-1].payload.status == "failed"
        and "no agent runner is configured" in events[-1].payload.error
    )


@pytest.mark.requirement("BACKEND-API-008.S5")
async def test_interrupted_runs_are_closed_on_startup(tmp_path) -> None:
    first = make_app(tmp_path)
    store = first.state.store
    project = store.create_project("p")
    run_id = store.create_run(project.id)
    store.append_event(
        run_id,
        "run.started",
        {"user_message_id": "m", "provider": "scripted", "model": "x"},
    )
    store.append_event(run_id, "step.started", step_started("s1"))

    second = create_app(
        db_path=str(tmp_path / "t.db"),
        settings=Settings(),
        runner=finishing_runner(),
    )
    events = second.state.store.list_events(run_id)
    assert [e.type for e in events][-2:] == ["step.finished", "run.finished"]
    assert (
        events[-1].payload.status == "failed" and "restart" in events[-1].payload.error
    )
    async with client_for(second) as client:
        response = await client.post(
            f"/api/projects/{project.id}/runs", json={"message": "again"}
        )
        await second.state.manager.wait(response.json()["run_id"])
    assert response.status_code == 202


@pytest.mark.requirement("BACKEND-API-008.S6")
async def test_runner_raises_after_finishing(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        ctx.emit("run.finished", finish("completed"))
        raise RuntimeError("late")

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid, _, events = await run_to_end(app, client)
        again = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "again"}
        )
    done = only_finish(events)
    assert len(done) == 1 and done[0].payload.status == "completed"
    assert [e.type for e in events] == ["run.started", "run.finished"]
    assert (
        again.status_code == 202
        and json.loads(done[0].model_dump_json())["payload"]["error"] is None
    )
