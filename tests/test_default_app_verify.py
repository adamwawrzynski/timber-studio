"""VERIFY-011: the default app wires the kernel, the gate and the demo repair story."""

import sys
from pathlib import Path
from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.providers.scripted import ScriptedProvider
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.app import create_default_app
from tests.api_helpers import client_for, new_project, parse_sse, post_run


def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, verify: str = "on") -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "scripted")
    monkeypatch.setenv("TIMBER_VERIFY", verify)
    monkeypatch.setenv("TIMBER_WARMUP", "off")


async def _run_demo(client: Any) -> tuple[str, list[dict[str, Any]]]:
    project_id = await new_project(client)
    run_id = await post_run(client, project_id, "plant stand")
    response = await client.get(f"/api/runs/{run_id}/events")
    return project_id, [frame["data"] for frame in parse_sse(response.text)]


def _check_outputs(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    check_ids = {
        e["payload"]["step_id"]
        for e in events
        if e["type"] == "step.started" and e["payload"]["kind"] == "check"
    }
    return [
        e["payload"]["output"]
        for e in events
        if e["type"] == "step.finished" and e["payload"]["step_id"] in check_ids
    ]


@pytest.mark.requirement("VERIFY-011.S1")
@pytest.mark.anyio
async def test_scripted_demo_repairs_itself_and_ends_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    async with client_for(create_default_app()) as client:
        project_id, events = await _run_demo(client)
        outputs = _check_outputs(events)
        assert [o["verdict"] for o in outputs] == ["REPAIR", "PASS"]
        assert events[-1]["payload"]["status"] == "completed"
        detail = (await client.get(f"/api/projects/{project_id}")).json()
        assert len(detail["current_revision"]["parts"]) == 6
        messages = [e for e in events if e["type"] == "assistant.message"]
        assert "6 parts" in messages[-1]["payload"]["text"]
        answer = (await client.get(f"/api/projects/{project_id}/verification")).json()
        assert answer["report"]["verdict"] == "PASS"
        assert answer["report"]["stale"] is False
        assert answer["stale"] is False


@pytest.mark.requirement("VERIFY-011.S2")
@pytest.mark.anyio
async def test_gate_can_be_switched_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, verify="off")
    seen: list[str] = []
    provider = ScriptedProvider.plant_stand(planned=True)
    complete = provider.complete

    async def spying(messages: Any, tool_specs: Any, on_text: Any = None) -> Any:
        seen.extend(spec.name for spec in tool_specs)
        return await complete(messages, tool_specs, on_text)

    provider.complete = spying  # type: ignore[method-assign]
    monkeypatch.setattr(
        ScriptedProvider,
        "plant_stand",
        classmethod(lambda cls, planned=False: provider),
    )
    async with client_for(create_default_app()) as client:
        _, events = await _run_demo(client)
    assert _check_outputs(events) == []
    assert "verify_design" in seen


@pytest.mark.requirement("VERIFY-011.S3")
@pytest.mark.anyio
async def test_broken_kernel_degrades_to_inconclusive_not_a_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    monkeypatch.setitem(sys.modules, "cadquery", None)  # makes `import cadquery` fail
    async with client_for(create_default_app()) as client:
        _, events = await _run_demo(client)
        assert [o["verdict"] for o in _check_outputs(events)] == ["INCONCLUSIVE"]
        assert events[-1]["payload"]["status"] == "completed"
        assert (await client.get("/api/health")).status_code == 200


@pytest.mark.requirement("VERIFY-011.S4")
@pytest.mark.anyio
async def test_demo_without_a_gate_is_unchanged() -> None:
    emit = EventRecorder()
    project = InMemoryProjectState()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="plant stand",
        provider=ScriptedProvider.plant_stand(),
        tools=default_tools(),
        project=project,
        emit=emit,
    )
    types = [t for t, _ in emit.events]
    kinds = [p["kind"] for t, p in emit.events if t == "step.started"]
    assert kinds == ["tool"] * 6
    assert len(project.revisions[-1].parts) == 6
    texts = [p["text"] for t, p in emit.events if t == "assistant.message"]
    assert texts[-1] == "The plant stand is ready: 6 parts, about 100 cm tall."
    assert types.count("assistant.message") == 4
    finished = [p for t, p in emit.events if t == "run.finished"]
    assert finished[-1]["usage"]["iterations"] == 4


@pytest.mark.requirement("AGENT-LOOP-083.S1")
@pytest.mark.anyio
async def test_default_app_offers_the_new_tools_and_the_answer_endpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path, verify="off")
    seen: list[str] = []
    provider = ScriptedProvider.plant_stand(planned=True)
    complete = provider.complete

    async def spying(messages: Any, tool_specs: Any, on_text: Any = None) -> Any:
        seen.extend(spec.name for spec in tool_specs)
        return await complete(messages, tool_specs, on_text)

    provider.complete = spying  # type: ignore[method-assign]
    monkeypatch.setattr(
        ScriptedProvider,
        "plant_stand",
        classmethod(lambda cls, planned=False: provider),
    )
    async with client_for(create_default_app()) as client:
        await _run_demo(client)
        answer = await client.post("/api/runs/nope/answer", json={"answer": "x"})
    expected = {
        "move_part", "resize_part", "rename_part", "set_material", "duplicate_part",
        "add_joint", "ask_user", "add_part", "remove_part", "get_project_summary",
        "verify_design",
    }  # fmt: skip
    assert expected <= set(seen)
    assert answer.status_code == 404
