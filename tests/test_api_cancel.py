import asyncio

import pytest

from src.api.runs import RunContext
from tests.api_helpers import (
    client_for,
    finish,
    make_app,
    new_project,
    post_run,
    step_finished,
    step_started,
)

pytestmark = pytest.mark.anyio


def types(app, run_id):
    return [
        (e.type, getattr(e.payload, "status", None))
        for e in app.state.store.list_events(run_id)
    ]


@pytest.mark.requirement("BACKEND-API-011.S1")
async def test_cooperative_cancel(tmp_path) -> None:
    started, seen = asyncio.Event(), []

    async def runner(ctx: RunContext) -> None:
        started.set()
        while not ctx.cancelled():
            await asyncio.sleep(0)
        seen.append(True)
        ctx.emit("run.finished", finish("cancelled"))

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await started.wait()
        response = await client.post(f"/api/runs/{run_id}/cancel")
        await app.state.manager.wait(run_id)
        status = (await client.get(f"/api/runs/{run_id}")).json()["status"]
    assert response.status_code == 202 and seen == [True] and status == "cancelled"


def blocking_ignoring_cancel(started: asyncio.Event, handle_cancel: bool):
    calls = []

    async def runner(ctx: RunContext) -> None:
        calls.append(ctx.run_id)
        if len(calls) > 1:
            ctx.emit("run.finished", finish())
            return
        ctx.emit("step.started", step_started("s1"))
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            if handle_cancel:
                ctx.emit(
                    "step.finished",
                    {**step_finished("s1", "error"), "error": "cancelled"},
                )
                ctx.emit("run.finished", finish("cancelled"))
            raise

    return runner


@pytest.mark.requirement("BACKEND-API-011.S2")
async def test_unresponsive_runner_is_cancelled_by_backend(tmp_path) -> None:
    started = asyncio.Event()
    app = make_app(
        tmp_path,
        blocking_ignoring_cancel(started, handle_cancel=False),
        cancel_grace_s=0.05,
    )
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await started.wait()
        await client.post(f"/api/runs/{run_id}/cancel")
        await app.state.manager.wait(run_id)
        again = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "again"}
        )
        await app.state.manager.wait(again.json()["run_id"])
    assert types(app, run_id) == [
        ("run.started", None),
        ("step.started", None),
        ("step.finished", "error"),
        ("run.finished", "cancelled"),
    ]
    assert again.status_code == 202


@pytest.mark.requirement("BACKEND-API-011.S5")
async def test_runner_finishes_itself_during_forced_cancel(tmp_path) -> None:
    started = asyncio.Event()
    app = make_app(
        tmp_path,
        blocking_ignoring_cancel(started, handle_cancel=True),
        cancel_grace_s=0.05,
    )
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await started.wait()
        await client.post(f"/api/runs/{run_id}/cancel")
        await app.state.manager.wait(run_id)
        again = await client.post(
            f"/api/projects/{pid}/runs", json={"message": "again"}
        )
        await app.state.manager.wait(again.json()["run_id"])
    assert types(app, run_id) == [
        ("run.started", None),
        ("step.started", None),
        ("step.finished", "error"),
        ("run.finished", "cancelled"),
    ]
    assert again.status_code == 202


@pytest.mark.requirement("BACKEND-API-011.S3")
async def test_cancel_after_finish_is_a_noop(tmp_path) -> None:
    async def runner(ctx: RunContext) -> None:
        ctx.emit("run.finished", finish())

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        before = app.state.store.list_events(run_id)
        response = await client.post(f"/api/runs/{run_id}/cancel")
    assert response.status_code == 200 and app.state.store.list_events(run_id) == before


@pytest.mark.requirement("BACKEND-API-011.S4")
async def test_cancel_unknown_run(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as client:
        response = await client.post("/api/runs/nope/cancel")
    assert response.status_code == 404 and "detail" in response.json()


@pytest.mark.requirement("BACKEND-API-022.S1")
async def test_cancel_of_run_without_flag_in_this_process(tmp_path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = app.state.store.create_run(
            pid
        )  # running in the db, unknown to the manager
        response = await client.post(f"/api/runs/{run_id}/cancel")
    assert response.status_code == 200
    assert app.state.store.get_run(run_id).status == "running"
    assert app.state.store.list_events(run_id) == []


@pytest.mark.requirement("BACKEND-API-022.S2")
async def test_runner_cancelled_from_outside(tmp_path) -> None:
    async def runner(ctx) -> None:
        raise asyncio.CancelledError

    app = make_app(tmp_path, runner)
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
    finished = app.state.store.list_events(run_id)[-1]
    assert finished.type == "run.finished"
    assert (finished.payload.status, finished.payload.error) == ("cancelled", None)


@pytest.mark.requirement("BACKEND-API-022.S3")
async def test_ensure_finished_on_unknown_run(tmp_path) -> None:
    app = make_app(tmp_path)
    app.state.manager.ensure_finished("nope", "failed", "x")
    assert app.state.store.list_events("nope") == []
