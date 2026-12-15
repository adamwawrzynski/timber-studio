"""The planning step: plan first, follow it, finish it (harness-enforced), and physical dowels."""

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.furniture_tools import furniture_tools
from src.agent.loop import run_agent
from src.agent.plan_tools import PlanFlow
from src.agent.ports import NewPart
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


def _call(tool: str, /, **args: object) -> ToolCall:
    return ToolCall(f"c-{tool}", tool, args)


async def _run(store: Store, project: str, provider: FakeProvider, state=None):
    flow, emit = PlanFlow(store), EventRecorder()
    result = await run_agent(
        run_id=store.create_run(project),
        project_id=project,
        user_message="go",
        provider=provider,
        tools=flow.guard([*default_tools(), *furniture_tools(), *flow.tools()]),
        project=state or InMemoryProjectState(),
        emit=emit,
        plan_check=flow.open_steps,
    )
    return result, emit, provider


def _outputs(emit: EventRecorder) -> list[dict]:
    return [p for t, p in emit.events if t == "step.finished"]


async def test_editing_needs_the_plan_and_plan_steps_are_plan_steps() -> None:
    store = Store()
    project = store.create_project("p").id
    steps = [{"text": "Shelf"}]
    provider = FakeProvider(
        [
            turn("", _call("add_part", **PART)),  # refused: plan not read yet
            turn("", _call("get_plan")),  # nothing to read
            turn("", _call("add_part", **PART)),  # refused: no plan exists
            turn("", _call("set_plan", steps=steps)),
            turn(
                "",
                _call("add_part", **PART),
                _call("update_plan_step", step=1, status="done"),
            ),
            turn("done"),
        ]
    )
    state = InMemoryProjectState()
    result, emit, _ = await _run(store, project, provider, state)
    outs = _outputs(emit)
    assert [o["status"] for o in outs] == ["error", "ok", "error", "ok", "ok", "ok"]
    assert "plan_required" in outs[0]["error"]
    assert len(state.current_parts()) == 1 and result.status == "completed"
    started = [p for t, p in emit.events if t == "step.started"]
    assert [(s["kind"], s["phase"]) for s in started[1:2] + started[3:4]] == [
        ("plan", "plan")
    ] * 2


async def test_unfinished_steps_send_the_agent_back_to_work() -> None:
    store = Store()
    project = store.create_project("p").id
    store.plans.save(
        project, [{"text": "A", "status": "done"}, {"text": "B", "status": "pending"}]
    )
    provider = FakeProvider(
        [
            turn("", _call("get_plan"), _call("add_part", **PART)),
            turn("finished"),  # step B is still open
            turn("", _call("update_plan_step", step=2, status="dropped")),
            turn("really finished"),
        ]
    )
    result, _, provider = await _run(store, project, provider)
    assert result.status == "completed"
    reminder = provider.calls[2][
        -1
    ].text  # the user message added after the first "finished"
    assert "2. B (pending)" in reminder
    assert store.plans.get(project)[1]["status"] == "dropped"


async def test_a_run_that_never_planned_is_not_nagged() -> None:
    store = Store()
    project = store.create_project("p").id
    store.plans.save(project, [{"text": "B", "status": "pending"}])
    result, emit, _ = await _run(store, project, FakeProvider([turn("just talking")]))
    assert result.status == "completed" and not _outputs(emit)


async def test_add_joint_stores_both_sides_with_glue_and_adds_no_part() -> None:
    state = InMemoryProjectState()
    for name, y in (("Post", 70), ("Rail", 10)):
        spec = {
            **PART,
            "name": name,
            "size_mm": [100, 100, 100],
            "position_mm": [0, y, 0],
        }
        state.add_part(NewPart(**spec), run_id="s", summary="s")
    joint = {
        "part_id": "P-001",
        "with_part": "P-002",
        "kind": "dowel",
        "position_mm": [0, 20, 0],
        "axis": "x",
        "width_mm": 10,
        "length_mm": 40,
        "glue": True,
    }
    flow_tools = [*default_tools(), *furniture_tools()]
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="go",
        provider=FakeProvider(
            [
                turn("", _call("add_joint", **joint)),
                turn("", _call("add_joint", **{**joint, "kind": "dovetail"})),
                turn("done"),
            ]
        ),
        tools=flow_tools,
        project=state,
        emit=emit,
    )
    a, b = state.current_parts()
    assert (
        len(state.current_parts()) == 2
    )  # the dowel is added to the model by the kernel, not as a part
    assert [(j.kind, j.role, j.glue) for j in a.joints] == [
        ("dowel", "hole", True),
        ("dovetail", "tenon", True),
    ]
    assert [j.role for j in b.joints] == ["hole", "mortise"]


async def test_a_dowel_joint_passes_verification_with_the_real_kernel() -> None:
    pytest.importorskip("cadquery")
    from src.agent.furniture_tools import _add_joint, _AddJoint
    from src.agent.tools import ToolContext
    from src.geometry.cadquery_kernel import CadQueryKernel
    from src.verify.engine import verify_revision
    from src.verify.models import CheckStatus, VerifyConfig

    state = InMemoryProjectState()
    for name, size, y in (("Post", 100, 50), ("Top", 20, 110)):
        spec = {
            **PART,
            "name": name,
            "size_mm": [300 if y > 100 else 100, size, 100],
            "position_mm": [0, y, 0],
        }
        state.add_part(NewPart(**spec), run_id="s", summary="s")
    ctx = ToolContext(project=state, run_id="r")
    _add_joint(
        _AddJoint(
            part_id="P-001",
            with_part="P-002",
            kind="dowel",
            position_mm=[0, 100, 0],
            axis="y",
            width_mm=10,
            length_mm=40,
            glue=True,
        ),
        ctx,
    )
    report = verify_revision(state.current_revision(), CadQueryKernel(), VerifyConfig())
    required = {c.check_id: c.status for c in report.checks if c.required}
    assert required["connectivity"] == CheckStatus.PASS
    assert required["part_interference"] == CheckStatus.PASS
    assert required["fastening"] == CheckStatus.PASS
    assert required["joint_validity"] == CheckStatus.PASS
