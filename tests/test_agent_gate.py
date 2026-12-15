"""VERIFY-010.S1-S8: the completion-gate hook in run_agent, driven by a stub gate."""

from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.ports import GateOutcome
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import Budget, ToolCall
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


class StubGate:
    """Returns the queued outcomes in order, then repeats the last one."""

    def __init__(
        self, outcomes: list[Verdict] | Exception, max_repair_rounds: int = 2
    ) -> None:
        self.outcomes = outcomes
        self.max_repair_rounds = max_repair_rounds
        self.calls = 0

    async def check(self, project: Any) -> GateOutcome:
        self.calls += 1
        if isinstance(self.outcomes, Exception):
            raise self.outcomes
        verdict = self.outcomes[min(self.calls, len(self.outcomes)) - 1]
        return GateOutcome(
            verdict=verdict,
            report={"verdict": verdict.value, "summary": f"round {self.calls}"},
            feedback=f"fix it (round {self.calls})",
        )


async def _run(provider: FakeProvider, gate: StubGate | None, **kwargs: Any):
    emit = EventRecorder()
    result = await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="build",
        provider=provider,
        tools=default_tools(),
        project=InMemoryProjectState(),
        emit=emit,
        gate=gate,
        **kwargs,
    )
    return emit, result


def _checks(emit: EventRecorder) -> list[dict[str, Any]]:
    return [p for t, p in emit.events if t == "step.started" and p["kind"] == "check"]


@pytest.mark.requirement("VERIFY-010.S1")
@pytest.mark.anyio
async def test_without_a_gate_nothing_changes() -> None:
    emit, result = await _run(FakeProvider([turn("", _add()), turn("done")]), None)
    assert result.status == "completed"
    assert _checks(emit) == []
    assert emit.types == [
        "step.started",
        "step.finished",
        "revision.created",
        "assistant.delta",
        "assistant.message",
        "run.finished",
    ]


@pytest.mark.requirement("VERIFY-010.S2")
@pytest.mark.anyio
async def test_chat_only_run_is_not_gated() -> None:
    gate = StubGate([Verdict.PASS])
    emit, result = await _run(FakeProvider([turn("hello")]), gate)
    assert result.status == "completed"
    assert gate.calls == 0
    assert _checks(emit) == []


@pytest.mark.requirement("VERIFY-010.S3")
@pytest.mark.anyio
async def test_passing_design_completes_after_one_check_step() -> None:
    gate = StubGate([Verdict.PASS])
    emit, result = await _run(FakeProvider([turn("", _add()), turn("done")]), gate)
    assert result.status == "completed"
    assert gate.calls == 1
    structural = [t for t in emit.types if not t.startswith("assistant.")]
    assert structural == [
        "step.started",
        "step.finished",
        "revision.created",
        "step.started",
        "step.finished",
        "run.finished",
    ]
    (check,) = _checks(emit)
    assert (check["name"], check["phase"], check["input"]) == (
        "verify_design",
        "verify",
        {},
    )
    finished = [p for t, p in emit.events if t == "step.finished"][-1]
    assert finished["step_id"] == check["step_id"]
    assert finished["status"] == "ok"
    assert finished["output"]["verdict"] == "PASS"
    assert emit.events[-1][1]["status"] == "completed"


@pytest.mark.requirement("VERIFY-010.S4")
@pytest.mark.anyio
async def test_repair_feeds_feedback_back_and_agent_fixes_design() -> None:
    gate = StubGate([Verdict.REPAIR, Verdict.PASS])
    provider = FakeProvider(
        [
            turn("", _add("c1"), _add("c2")),
            turn("done"),
            turn("", ToolCall("c3", "remove_part", {"part_id": "P-002"})),
            turn("fixed"),
        ]
    )
    emit, result = await _run(provider, gate)
    assert result.status == "completed"
    last = provider.calls[2][-1]
    assert (last.role, last.text) == ("user", "fix it (round 1)")
    checks = _checks(emit)
    assert [c["step_id"] for c in checks] == ["step-3", "step-5"]
    outputs = [
        p["output"]["verdict"]
        for t, p in emit.events
        if t == "step.finished" and p["step_id"] in {"step-3", "step-5"}
    ]
    assert outputs == ["REPAIR", "PASS"]


@pytest.mark.requirement("VERIFY-010.S5")
@pytest.mark.anyio
async def test_repair_rounds_are_bounded() -> None:
    gate = StubGate([Verdict.REPAIR], max_repair_rounds=1)
    emit, result = await _run(
        FakeProvider([turn("", _add()), turn("a"), turn("b")]), gate
    )
    assert result.status == "completed"
    assert len(_checks(emit)) == 2
    assert gate.calls == 2


@pytest.mark.requirement("VERIFY-010.S6")
@pytest.mark.anyio
async def test_crashing_gate_does_not_crash_the_run() -> None:
    gate = StubGate(RuntimeError("secret detail"))
    emit, result = await _run(FakeProvider([turn("", _add()), turn("done")]), gate)
    assert result.status == "completed"
    finished = [p for t, p in emit.events if t == "step.finished"][-1]
    assert finished["status"] == "error"
    assert "secret detail" not in str(emit.events)
    assert emit.events[-1][1]["status"] == "completed"


@pytest.mark.requirement("VERIFY-010.S7")
@pytest.mark.anyio
async def test_normal_budget_still_bounds_repair() -> None:
    gate = StubGate([Verdict.REPAIR], max_repair_rounds=99)
    emit, result = await _run(
        FakeProvider([turn("", _add()), turn("a"), turn("b")]),
        gate,
        budget=Budget(max_iterations=3),
    )
    assert result.status == "budget_exceeded"
    assert emit.events[-1][1]["status"] == "budget_exceeded"


@pytest.mark.requirement("VERIFY-010.S8")
@pytest.mark.anyio
async def test_cancellation_wins_over_the_gate() -> None:
    gate = StubGate([Verdict.PASS])
    provider = FakeProvider([turn("", _add()), turn("done")])
    emit, result = await _run(
        provider, gate, cancelled=lambda: len(provider.calls) >= 2
    )
    assert result.status == "cancelled"
    assert gate.calls == 0
    assert _checks(emit) == []
