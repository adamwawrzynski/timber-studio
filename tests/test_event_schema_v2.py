"""BACKEND-API-100: phase, decision and revision links in the event schema (old events still load)."""

import json

import pytest
from pydantic import ValidationError

from src.domain.events import AgentEvent, EVENT_PAYLOADS
from tests.api_helpers import (
    client_for,
    finish,
    finishing_runner,
    make_app,
    new_project,
    post_run,
    step_finished,
    step_started,
)

pytestmark = pytest.mark.anyio


@pytest.mark.requirement("BACKEND-API-100.S1")
def test_new_fields_validate_and_unknown_phase_is_rejected() -> None:
    started = {**_started(), "phase": "diagnose", "decision_id": "dec-1"}
    assert EVENT_PAYLOADS["step.started"].model_validate(started).decision_id == "dec-1"  # type: ignore[attr-defined]
    finished = {**_finished(), "revision_id": "rev-1"}
    assert (
        EVENT_PAYLOADS["step.finished"].model_validate(finished).revision_id == "rev-1"
    )  # type: ignore[attr-defined]
    decision = EVENT_PAYLOADS["decision.recorded"].model_validate(
        {"decision_id": "dec-1", "text": "why"}
    )
    assert decision.text == "why"  # type: ignore[attr-defined]
    with pytest.raises(ValidationError):
        EVENT_PAYLOADS["step.started"].model_validate(
            {**_started(), "phase": "daydream"}
        )
    with pytest.raises(ValidationError):
        EVENT_PAYLOADS["decision.recorded"].model_validate(
            {"decision_id": "d", "text": "t", "extra": 1}
        )


@pytest.mark.requirement("BACKEND-API-100.S2")
async def test_old_stored_events_still_load(tmp_path) -> None:
    app = make_app(
        tmp_path,
        finishing_runner(
            ("step.started", step_started()), ("step.finished", step_finished())
        ),
    )
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        events = (await client.get(f"/api/runs/{run_id}")).json()["events"]
    started = next(e for e in events if e["type"] == "step.started")["payload"]
    finished = next(e for e in events if e["type"] == "step.finished")["payload"]
    assert started["phase"] is None and started.get("decision_id") is None
    assert finished.get("revision_id") is None
    old = {
        "seq": 1,
        "run_id": "r",
        "project_id": "p",
        "ts": "2026-12-14T10:00:00Z",
        "type": "step.started",
        "payload": _started(),
    }
    assert AgentEvent.model_validate(json.loads(json.dumps(old))).payload.phase is None  # type: ignore[attr-defined]


@pytest.mark.requirement("BACKEND-API-100.S3")
async def test_decision_events_replay_in_order(tmp_path) -> None:
    decision = ("decision.recorded", {"decision_id": "dec-1", "text": "Base first"})
    app = make_app(
        tmp_path,
        finishing_runner(
            decision,
            ("step.started", {**step_started(), "decision_id": "dec-1"}),
            ("step.finished", step_finished()),
        ),
    )
    async with client_for(app) as client:
        pid = await new_project(client)
        run_id = await post_run(client, pid)
        await app.state.manager.wait(run_id)
        events = (await client.get(f"/api/runs/{run_id}")).json()["events"]
        sse = (await client.get(f"/api/runs/{run_id}/events")).text
    assert [e["type"] for e in events] == [
        "run.started",
        "decision.recorded",
        "step.started",
        "step.finished",
        "run.finished",
    ]
    assert [e["seq"] for e in events] == [1, 2, 3, 4, 5]
    assert events[1]["payload"] == {"decision_id": "dec-1", "text": "Base first"}
    assert "event: agent_event" in sse and "decision.recorded" in sse
    assert finish()["status"] == "completed"


def _started() -> dict:
    return {
        "step_id": "s1",
        "kind": "tool",
        "name": "add_part",
        "phase": None,
        "input": {},
    }


def _finished() -> dict:
    return {
        "step_id": "s1",
        "status": "ok",
        "output": {},
        "duration_ms": 1,
        "error": None,
    }
