"""AGENT-LOOP-100..102: phases, recorded decisions and revision links on steps."""

from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.ports import GateOutcome
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from src.verify.models import Verdict
from tests.agent_fakes import FakeProvider, turn

BOX = {
    "name": "board",
    "size_mm": [100, 20, 50],
    "position_mm": [0, 0, 0],
    "material": "oak",
    "color": "#aa8855",
}


def _add(call_id: str = "c1") -> ToolCall:
    return ToolCall(call_id, "add_part", dict(BOX))


def _summary(call_id: str = "c9") -> ToolCall:
    return ToolCall(call_id, "get_project_summary", {})


class Gate:
    max_repair_rounds = 2

    def __init__(self, verdicts: list[Verdict]) -> None:
        self.verdicts, self.calls = verdicts, 0

    async def check(self, project: Any) -> GateOutcome:
        verdict = self.verdicts[min(self.calls, len(self.verdicts) - 1)]
        self.calls += 1
        return GateOutcome(
            verdict, {"verdict": verdict.value, "summary": "s"}, "fix it"
        )


async def _run(turns: list, verdicts: list[Verdict] | None = None) -> EventRecorder:
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="hi",
        provider=FakeProvider(turns),
        tools=default_tools(),
        project=InMemoryProjectState(),
        emit=emit,
        gate=Gate(verdicts or [Verdict.PASS]),
    )
    return emit


def _payloads(emit: EventRecorder, event_type: str) -> list[dict[str, Any]]:
    return [p for t, p in emit.events if t == event_type]


@pytest.mark.requirement("AGENT-LOOP-100.S1")
@pytest.mark.anyio
async def test_phases_before_a_repair_round() -> None:
    emit = await _run([turn("", _summary()), turn("", _add()), turn("done")])
    assert [p["phase"] for p in _payloads(emit, "step.started")] == [
        "understand",
        "design",
        "verify",
    ]


@pytest.mark.requirement("AGENT-LOOP-100.S2")
@pytest.mark.anyio
async def test_phases_in_a_repair_round() -> None:
    turns = [
        turn("", _add()),
        turn("done"),
        turn("", _summary()),
        turn("", _add("c2")),
        turn("done again"),
    ]
    emit = await _run(turns, [Verdict.REPAIR, Verdict.PASS])
    phases = [p["phase"] for p in _payloads(emit, "step.started")]
    assert phases == ["design", "verify", "diagnose", "redesign", "verify_again"]


@pytest.mark.requirement("AGENT-LOOP-101.S1")
@pytest.mark.anyio
async def test_decision_precedes_its_steps() -> None:
    emit = await _run([turn("I'll add a base", _add(), _add("c2")), turn("done")])
    decisions = _payloads(emit, "decision.recorded")
    assert decisions == [{"decision_id": "dec-1", "text": "I'll add a base"}]
    assert emit.types.index("decision.recorded") < emit.types.index("step.started")
    tool_steps = [p for p in _payloads(emit, "step.started") if p["kind"] == "tool"]
    assert [p["decision_id"] for p in tool_steps] == ["dec-1", "dec-1"]


@pytest.mark.requirement("AGENT-LOOP-101.S2")
@pytest.mark.anyio
async def test_no_text_no_decision() -> None:
    emit = await _run([turn("", _add()), turn("done")])
    assert "decision.recorded" not in emit.types
    assert [p["decision_id"] for p in _payloads(emit, "step.started")] == [None, None]


@pytest.mark.requirement("AGENT-LOOP-102.S1")
@pytest.mark.anyio
async def test_mutating_step_links_its_revision() -> None:
    emit = await _run([turn("", _add()), turn("done")])
    finished = _payloads(emit, "step.finished")[0]
    created = _payloads(emit, "revision.created")[0]
    assert finished["revision_id"] == created["revision_id"]


@pytest.mark.requirement("AGENT-LOOP-102.S2")
@pytest.mark.anyio
async def test_gate_links_checked_revision_and_read_only_step_none() -> None:
    emit = await _run([turn("", _summary()), turn("", _add()), turn("done")])
    finished = _payloads(emit, "step.finished")
    assert finished[0]["revision_id"] is None
    assert (
        finished[2]["revision_id"]
        == _payloads(emit, "revision.created")[0]["revision_id"]
    )
