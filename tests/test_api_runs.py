import asyncio

import pytest

from src.api.runs import RunContext
from tests.api_helpers import (
    client_for,
    finish,
    finishing_runner,
    make_app,
    new_project,
    post_run,
    step_started,
)

pytestmark = pytest.mark.anyio


def blocking_runner(gate: asyncio.Event, started: asyncio.Event | None = None):
    async def runner(ctx: RunContext) -> None:
        if started:
            ctx.emit("step.started", step_started())
            started.set()
        await gate.wait()
        ctx.emit("run.finished", finish())

    return runner


@pytest.mark.requirement("BACKEND-API-006.S1")
async def test_run_accepted_and_message_stored_first(tmp_path) -> None:
    gate = asyncio.Event()
    app = make_app(tmp_path, blocking_runner(gate))
    async with client_for(app) as client:
        pid = await new_project(client)
        response = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "hi there"}
        )
        run_id = response.json()["run_id"]
        messages = (await client.get(f"/api/projects/{pid}/messages")).json()
        status = (await client.get(f"/api/runs/{run_id}")).json()["status"]
        gate.set()
        await app.state.manager.wait(run_id)
    assert response.status_code == 202
    assert [m["text"] for m in messages] == ["hi there"] and status == "running"


@pytest.mark.requirement("BACKEND-API-006.S6")
async def test_user_message_carries_run_id(tmp_path) -> None:
    app = make_app(tmp_path, finishing_runner())
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid, "hello")
        await app.state.manager.wait(run_id)
        (message,) = (await client.get(f"/api/projects/{pid}/messages")).json()
    assert (message["role"], message["text"], message["run_id"]) == (
        "user",
        "hello",
        run_id,
    )


@pytest.mark.requirement("BACKEND-API-006.S2")
async def test_run_for_unknown_project(tmp_path) -> None:
    async with client_for(make_app(tmp_path, finishing_runner())) as client:
        response = await client.post("/api/projects/nope/runs", json={"message": "hi"})
    assert response.status_code == 404


@pytest.mark.requirement("BACKEND-API-006.S3")
@pytest.mark.parametrize("payload", [{}, {"message": ""}, {"message": "  "}])
async def test_blank_message_rejected(tmp_path, payload) -> None:
    app = make_app(tmp_path, finishing_runner())
    async with client_for(app) as client:
        pid = await new_project(client)
        response = await client.post(f"/api/projects/{pid}/runs", json=payload)
        messages = (await client.get(f"/api/projects/{pid}/messages")).json()
        runs = (await client.get(f"/api/projects/{pid}/runs")).json()
    assert response.status_code == 422 and messages == [] and runs == []


@pytest.mark.requirement("BACKEND-API-006.S4")
async def test_second_concurrent_run_refused(tmp_path) -> None:
    gate = asyncio.Event()
    app = make_app(tmp_path, blocking_runner(gate))
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid, "first")
        second = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "second"}
        )
        messages = (await client.get(f"/api/projects/{pid}/messages")).json()
        runs = (await client.get(f"/api/projects/{pid}/runs")).json()
        gate.set()
        await app.state.manager.wait(run_id)
    assert second.status_code == 409
    assert [m["text"] for m in messages] == ["first"] and len(runs) == 1


@pytest.mark.requirement("BACKEND-API-006.S5")
async def test_finished_run_frees_project(tmp_path) -> None:
    app = make_app(tmp_path, finishing_runner())
    async with client_for(app) as client:
        pid = await new_project(client)
        first = await post_run(client, pid)
        await app.state.manager.wait(first)
        second = await post_run(client, pid)
        await app.state.manager.wait(second)
    assert first != second


@pytest.mark.requirement("BACKEND-API-009.S1")
async def test_running_run_status(tmp_path) -> None:
    gate, started = asyncio.Event(), asyncio.Event()
    app = make_app(tmp_path, blocking_runner(gate, started))
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await started.wait()
        body = (await client.get(f"/api/runs/{run_id}")).json()
        gate.set()
        await app.state.manager.wait(run_id)
    assert body["status"] == "running" and body["project_id"] == pid
    assert [e["type"] for e in body["events"]] == ["run.started", "step.started"]


@pytest.mark.requirement("BACKEND-API-009.S2")
async def test_finished_run_status(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        ctx.emit("run.finished", finish("budget_exceeded"))

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        body = (await client.get(f"/api/runs/{run_id}")).json()
    assert body["status"] == "budget_exceeded"
    assert body["events"][-1]["type"] == "run.finished"


@pytest.mark.requirement("BACKEND-API-009.S3")
async def test_unknown_run_is_404(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.get("/api/runs/nope")
    assert response.status_code == 404 and "detail" in response.json()


@pytest.mark.requirement("BACKEND-API-012.S1")
async def test_run_list_includes_runs_without_assistant_message(tmp_path) -> None:
    gate, calls = asyncio.Event(), []

    async def runner(ctx: RunContext) -> None:
        calls.append(ctx.run_id)
        if len(calls) == 1:
            raise RuntimeError("early failure")
        await gate.wait()
        ctx.emit("run.finished", finish())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        first = await post_run(client, pid)
        await app.state.manager.wait(first)
        second = await post_run(client, pid)
        runs = (await client.get(f"/api/projects/{pid}/runs")).json()
        gate.set()
        await app.state.manager.wait(second)
    assert [(r["run_id"], r["status"]) for r in runs] == [
        (first, "failed"),
        (second, "running"),
    ]
    assert all(r["created_at"] for r in runs)
