"""Readiness gate: assess_readiness, the gate, the skip answer and question previews (READINESS-001 to 004)."""

import asyncio
from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.furniture_tools import furniture_tools
from src.agent.loop import run_agent
from src.agent.plan_tools import PlanFlow
from src.agent.questions import QuestionBroker, ask_user_tool
from src.agent.readiness import ReadinessFlow
from src.agent.requirement_tools import requirement_tools
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn

pytestmark = pytest.mark.anyio

PART = {
    "name": "Shelf",
    "size_mm": [600, 18, 300],
    "position_mm": [0, 100, 0],
    "material": "oak",
    "color": "#c9a66b",
}
KNOWN = {"furniture_type": "table", "overall_size_mm": [1200, 740, 600]}


def _call(tool: str, /, **args: object) -> ToolCall:
    return ToolCall(f"c-{tool}", tool, args)


class Rig:
    """A store, a broker and the guarded tool set of the default app (readiness outside plan)."""

    def __init__(self) -> None:
        self.store = Store()
        self.project = self.store.create_project("p").id
        self.broker = QuestionBroker()
        self.flow = ReadinessFlow(self.broker)
        plan = PlanFlow(self.store)
        self.tools = self.flow.guard(
            plan.guard(
                [
                    *default_tools(),
                    *furniture_tools(),
                    *plan.tools(),
                    *requirement_tools(self.store),
                    *self.flow.tools(),
                    ask_user_tool(self.broker, 5),
                ]
            )
        )
        self.state = InMemoryProjectState()

    def start(self, provider: FakeProvider) -> tuple[asyncio.Task, EventRecorder, str]:
        emit, run_id = EventRecorder(), self.store.create_run(self.project)
        task = asyncio.ensure_future(
            run_agent(
                run_id=run_id,
                project_id=self.project,
                user_message="go",
                provider=provider,
                tools=self.tools,
                project=self.state,
                emit=emit,
            )
        )
        return task, emit, run_id

    async def run(self, provider: FakeProvider) -> EventRecorder:
        task, emit, _ = self.start(provider)
        await task
        return emit

    async def answer_when_asked(self, run_id: str, text: str) -> None:
        for _ in range(400):
            if self.broker.is_waiting(run_id):
                assert self.broker.answer(run_id, text)
                return
            await asyncio.sleep(0.005)
        raise AssertionError("the question never started waiting")


def _finished(emit: EventRecorder) -> list[dict[str, Any]]:
    return [p for t, p in emit.events if t == "step.finished"]


@pytest.mark.requirement("READINESS-001.S1")
async def test_missing_dimensions_mean_not_ready_whatever_the_agent_says() -> None:
    emit = await Rig().run(
        FakeProvider(
            [
                turn("", _call("assess_readiness", furniture_type="table", missing=[])),
                turn("ok"),
            ]
        )
    )
    assert _finished(emit)[0]["output"] == {
        "ready": False,
        "missing": ["overall_size_mm"],
    }


@pytest.mark.requirement("READINESS-001.S2")
async def test_everything_known_means_ready() -> None:
    emit = await Rig().run(
        FakeProvider([turn("", _call("assess_readiness", **KNOWN)), turn("ok")])
    )
    assert _finished(emit)[0]["output"] == {"ready": True, "missing": []}


@pytest.mark.requirement("READINESS-001.S3")
async def test_the_agents_own_gaps_follow_the_harness_items() -> None:
    emit = await Rig().run(
        FakeProvider(
            [
                turn(
                    "",
                    _call("assess_readiness", **KNOWN, missing=["wood species"]),
                    _call("assess_readiness", missing=["wood species"]),
                ),
                turn("ok"),
            ]
        )
    )
    first, second = (o["output"] for o in _finished(emit)[:2])
    assert first == {"ready": False, "missing": ["wood species"]}
    assert second["missing"] == ["furniture_type", "overall_size_mm", "wood species"]


@pytest.mark.requirement("READINESS-002.S1")
async def test_an_edit_without_an_assessment_is_refused() -> None:
    rig = Rig()
    emit = await rig.run(
        FakeProvider([turn("", _call("add_part", **PART)), turn("ok")])
    )
    out = _finished(emit)[0]
    assert out["status"] == "error" and out["error"].startswith("readiness_required")
    assert rig.state.current_parts() == [] and out["revision_id"] is None


@pytest.mark.requirement("READINESS-002.S2")
async def test_a_ready_assessment_opens_the_gate() -> None:
    rig = Rig()
    emit = await rig.run(
        FakeProvider(
            [
                turn("", _call("assess_readiness", **KNOWN)),
                turn("", _call("set_plan", steps=[{"text": "Shelf"}])),
                turn("", _call("add_part", **PART)),
                turn("ok"),
            ]
        )
    )
    assert [o["status"] for o in _finished(emit)] == ["ok", "ok", "ok"]
    assert len(rig.state.current_parts()) == 1


@pytest.mark.requirement("READINESS-002.S3")
async def test_not_ready_blocks_planning_but_not_reading() -> None:
    emit = await Rig().run(
        FakeProvider(
            [
                turn("", _call("assess_readiness")),
                turn(
                    "",
                    _call("set_plan", steps=[{"text": "Shelf"}]),
                    _call("get_plan"),
                    _call("get_requirements"),
                ),
                turn("ok"),
            ]
        )
    )
    _, set_plan, get_plan, get_reqs = _finished(emit)
    assert set_plan["status"] == "error"
    assert set_plan["error"].startswith("readiness_required")
    assert get_plan["status"] == "ok" and get_reqs["status"] == "ok"


@pytest.mark.requirement("READINESS-002.S4")
async def test_a_later_not_ready_assessment_blocks_again() -> None:
    emit = await Rig().run(
        FakeProvider(
            [
                turn("", _call("assess_readiness", **KNOWN)),
                turn("", _call("assess_readiness")),
                turn("", _call("add_part", **PART)),
                turn("ok"),
            ]
        )
    )
    last = _finished(emit)[2]
    assert last["status"] == "error" and last["error"].startswith("readiness_required")


@pytest.mark.requirement("READINESS-003.S1")
async def test_a_skip_answer_unblocks_editing() -> None:
    rig = Rig()
    provider = FakeProvider(
        [
            turn("", _call("add_part", **PART)),
            turn("", _call("ask_user", question="Which table?")),
            turn("", _call("set_plan", steps=[{"text": "Shelf"}])),
            turn("", _call("add_part", **PART)),
            turn("ok"),
        ]
    )
    task, emit, run_id = rig.start(provider)
    await rig.answer_when_asked(run_id, "__skip__")
    await task
    outs = _finished(emit)
    assert outs[0]["status"] == "error"
    assert outs[1]["status"] == "ok" and outs[1]["output"]["answer"] == "skipped"
    assert "add_requirement" in outs[1]["output"]["instruction"]
    assert outs[2]["status"] == "ok" and outs[3]["status"] == "ok"
    assert len(rig.state.current_parts()) == 1


@pytest.mark.requirement("READINESS-003.S2")
async def test_after_a_skip_the_assessment_lists_what_was_assumed() -> None:
    rig = Rig()
    provider = FakeProvider(
        [
            turn("", _call("ask_user", question="Which table?")),
            turn(
                "",
                _call(
                    "assess_readiness", furniture_type="table", missing=["wood species"]
                ),
            ),
            turn("ok"),
        ]
    )
    task, emit, run_id = rig.start(provider)
    await rig.answer_when_asked(run_id, "__skip__")
    await task
    assert _finished(emit)[1]["output"] == {
        "ready": True,
        "missing": [],
        "assumed": ["overall_size_mm", "wood species"],
    }


@pytest.mark.requirement("READINESS-003.S3")
async def test_the_skip_does_not_carry_over_to_the_next_run() -> None:
    rig = Rig()
    task, _, run_id = rig.start(
        FakeProvider([turn("", _call("ask_user", question="?")), turn("ok")])
    )
    await rig.answer_when_asked(run_id, "__skip__")
    await task
    emit = await rig.run(
        FakeProvider([turn("", _call("add_part", **PART)), turn("ok")])
    )
    assert _finished(emit)[0]["error"].startswith("readiness_required")


@pytest.mark.requirement("READINESS-004.S1")
async def test_the_preview_is_in_the_step_input_and_changes_nothing() -> None:
    rig = Rig()
    preview = [PART, {**PART, "name": "Top", "position_mm": [0, 200, 0]}]
    task, emit, run_id = rig.start(
        FakeProvider(
            [
                turn("", _call("ask_user", question="Like this?", preview=preview)),
                turn("ok"),
            ]
        )
    )
    await rig.answer_when_asked(run_id, "yes")
    await task
    started = next(p for t, p in emit.events if t == "step.started")
    assert [p["name"] for p in started["input"]["preview"]] == ["Shelf", "Top"]
    assert rig.state.current_parts() == [] and "revision.created" not in emit.types


@pytest.mark.requirement("READINESS-004.S2")
async def test_an_invalid_preview_fails_the_step_without_waiting() -> None:
    rig = Rig()
    bad = {**PART, "size_mm": [600, 0, 300]}
    task, emit, run_id = rig.start(
        FakeProvider(
            [turn("", _call("ask_user", question="?", preview=[bad])), turn("ok")]
        )
    )
    await task
    assert _finished(emit)[0]["status"] == "error"
    assert not rig.broker.is_waiting(run_id)
