"""READINESS-005: the default app registers assess_readiness and enforces the gate."""

from pathlib import Path
from typing import Any

import pytest

from src.agent.providers.scripted import ScriptedProvider
from src.agent.types import ToolCall
from src.app import create_default_app
from tests.agent_fakes import FakeProvider, turn
from tests.api_helpers import client_for, new_project, parse_sse, post_run

PART = {
    "name": "Shelf",
    "size_mm": [600, 18, 300],
    "position_mm": [0, 100, 0],
    "material": "oak",
    "color": "#c9a66b",
}


async def _events(client: Any) -> list[dict[str, Any]]:
    project_id = await new_project(client)
    run_id = await post_run(client, project_id, "go")
    response = await client.get(f"/api/runs/{run_id}/events")
    return [frame["data"] for frame in parse_sse(response.text)]


def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "scripted")
    monkeypatch.setenv("TIMBER_WARMUP", "off")


@pytest.mark.requirement("READINESS-005.S1")
@pytest.mark.anyio
async def test_the_default_app_enforces_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    provider = FakeProvider([turn("", ToolCall("c1", "add_part", PART)), turn("done")])
    monkeypatch.setattr(
        ScriptedProvider,
        "plant_stand",
        classmethod(lambda cls, planned=False: provider),
    )
    async with client_for(create_default_app()) as client:
        events = await _events(client)
    finished = [e["payload"] for e in events if e["type"] == "step.finished"]
    assert finished[0]["status"] == "error"
    assert finished[0]["error"].startswith("readiness_required")
    # the provider was offered the tool and saw the refusal as an observation
    assert provider.calls and len(provider.calls) == 2


@pytest.mark.requirement("READINESS-005.S2")
@pytest.mark.anyio
async def test_the_scripted_default_run_passes_through_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _env(monkeypatch, tmp_path)
    async with client_for(create_default_app()) as client:
        events = await _events(client)
    started = [e["payload"] for e in events if e["type"] == "step.started"]
    names = [s["name"] for s in started]
    assert names[0] == "assess_readiness" and names.index("set_plan") > 0
    first = next(e for e in events if e["type"] == "step.finished")
    assert first["payload"]["status"] == "ok"
    assert any(e["type"] == "revision.created" for e in events)
    assert events[-1]["payload"]["status"] == "completed"
