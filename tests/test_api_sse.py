import asyncio

import pytest

from src.api.runs import RunContext
from tests.api_helpers import (
    client_for,
    finish,
    finishing_runner,
    make_app,
    new_project,
    parse_sse,
    post_run,
    say,
)

pytestmark = pytest.mark.anyio


async def finished_run(tmp_path, messages: int):
    runner = finishing_runner(
        *[("assistant.message", say(f"m{i}")) for i in range(messages)]
    )
    app = make_app(tmp_path, runner)
    client_cm = client_for(app)
    client = await client_cm.__aenter__()
    pid = await new_project(client)
    run_id = await post_run(client, pid)
    await app.state.manager.wait(run_id)
    return app, client_cm, client, run_id


@pytest.mark.requirement("BACKEND-API-010.S1")
async def test_replay_of_finished_run(tmp_path) -> None:
    _app, cm, client, run_id = await finished_run(tmp_path, 1)
    try:
        response = await client.get(f"/api/runs/{run_id}/events")
    finally:
        await cm.__aexit__(None, None, None)
    frames = parse_sse(response.text)
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [(f["id"], f["event"], f["data"]["seq"]) for f in frames] == [
        (i, "agent_event", i) for i in (1, 2, 3)
    ]
    assert [f["data"]["type"] for f in frames] == [
        "run.started",
        "assistant.message",
        "run.finished",
    ]


@pytest.mark.requirement("BACKEND-API-010.S2")
async def test_resume_with_after(tmp_path) -> None:
    _, cm, client, run_id = await finished_run(tmp_path, 3)
    try:
        response = await client.get(f"/api/runs/{run_id}/events", params={"after": 3})
    finally:
        await cm.__aexit__(None, None, None)
    assert [f["id"] for f in parse_sse(response.text)] == [4, 5]


@pytest.mark.requirement("BACKEND-API-010.S3")
async def test_resume_with_last_event_id(tmp_path) -> None:
    _, cm, client, run_id = await finished_run(tmp_path, 3)
    try:
        header = await client.get(
            f"/api/runs/{run_id}/events", headers={"Last-Event-ID": "3"}
        )
        both = await client.get(
            f"/api/runs/{run_id}/events",
            params={"after": 4},
            headers={"Last-Event-ID": "3"},
        )
    finally:
        await cm.__aexit__(None, None, None)
    assert [f["id"] for f in parse_sse(header.text)] == [4, 5]
    assert [f["id"] for f in parse_sse(both.text)] == [5]


@pytest.mark.requirement("BACKEND-API-010.S4")
async def test_live_delivery_without_gaps_or_duplicates(tmp_path) -> None:
    gate, emitted = asyncio.Event(), asyncio.Event()

    async def runner(ctx: RunContext) -> None:
        ctx.emit("assistant.message", say("first"))
        emitted.set()
        await gate.wait()
        ctx.emit("assistant.message", say("second"))
        ctx.emit("assistant.message", say("third"))
        ctx.emit("run.finished", finish())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await emitted.wait()
        stream = asyncio.create_task(client.get(f"/api/runs/{run_id}/events"))
        while not app.state.manager.subscribers.get(
            run_id
        ):  # wait until the stream has subscribed
            await asyncio.sleep(0)
        gate.set()
        response = await asyncio.wait_for(stream, 5)
        await app.state.manager.wait(run_id)
    assert [f["id"] for f in parse_sse(response.text)] == [1, 2, 3, 4, 5]


@pytest.mark.requirement("BACKEND-API-010.S5")
async def test_unknown_run_and_invalid_after(tmp_path) -> None:
    _, cm, client, run_id = await finished_run(tmp_path, 0)
    try:
        unknown = await client.get("/api/runs/nope/events")
        negative = await client.get(f"/api/runs/{run_id}/events", params={"after": -1})
        text = await client.get(f"/api/runs/{run_id}/events", params={"after": "abc"})
    finally:
        await cm.__aexit__(None, None, None)
    assert (unknown.status_code, negative.status_code, text.status_code) == (
        404,
        422,
        422,
    )


@pytest.mark.requirement("BACKEND-API-021.S1")
async def test_non_numeric_last_event_id_is_ignored(tmp_path) -> None:
    _, cm, client, run_id = await finished_run(tmp_path, 2)
    try:
        response = await client.get(
            f"/api/runs/{run_id}/events", headers={"Last-Event-ID": "abc"}
        )
    finally:
        await cm.__aexit__(None, None, None)
    assert response.status_code == 200
    assert [f["id"] for f in parse_sse(response.text)] == [1, 2, 3, 4]
