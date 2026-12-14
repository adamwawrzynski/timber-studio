"""Shared helpers for the API tests (runners, app/client factories, SSE parsing)."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI

from src.api.app import create_app
from src.api.runs import AgentRunner, RunContext, Settings

USAGE = {"input_tokens": 0, "output_tokens": 0, "iterations": 0, "tool_calls": 0}


def finish(status: str = "completed", error: str | None = None) -> dict[str, Any]:
    return {"status": status, "error": error, "usage": USAGE}


def say(text: str = "hi") -> dict[str, Any]:
    return {"message_id": "msg-1", "text": text}


def step_started(step_id: str = "s1") -> dict[str, Any]:
    return {
        "step_id": step_id,
        "kind": "tool",
        "name": "add_part",
        "phase": None,
        "input": {},
    }


def step_finished(step_id: str = "s1", status: str = "ok") -> dict[str, Any]:
    return {
        "step_id": step_id,
        "status": status,
        "output": {},
        "duration_ms": 1,
        "error": None,
    }


def finishing_runner(*events: tuple[str, dict[str, Any]]) -> AgentRunner:
    async def runner(ctx: RunContext) -> None:
        for event_type, payload in events:
            ctx.emit(event_type, payload)
        ctx.emit("run.finished", finish())

    return runner


def make_app(
    tmp_path: Path, runner: AgentRunner | None = None, **kwargs: Any
) -> FastAPI:
    kwargs.setdefault("settings", Settings(provider="scripted", model="scripted-1"))
    return create_app(db_path=str(tmp_path / "t.db"), runner=runner, **kwargs)


@asynccontextmanager
async def client_for(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


async def new_project(client: httpx.AsyncClient, name: str = "Plant stand") -> str:
    response = await client.post("/api/projects", json={"name": name})
    return response.json()["id"]


async def post_run(
    client: httpx.AsyncClient, project_id: str, message: str = "hello"
) -> str:
    response = await client.post(
        f"/api/projects/{project_id}/runs", json={"message": message}
    )
    assert response.status_code == 202, response.text
    return response.json()["run_id"]


def parse_sse(body: str) -> list[dict[str, Any]]:
    frames = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        frames.append(
            {
                "id": int(fields["id"]),
                "event": fields["event"],
                "data": json.loads(fields["data"]),
            }
        )
    return frames
