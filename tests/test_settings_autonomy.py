import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from src.api.runs import Settings
from src.settings.autonomy import guard_tools
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn
from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio

LEG = {
    "name": "Leg",
    "size_mm": [40, 750, 40],
    "position_mm": [0, 375, 0],
    "material": "oak",
    "color": "#c9a66b",
}


async def _run(
    store: Store, project: str, settings: Settings, state, *calls: ToolCall
) -> EventRecorder:
    emit = EventRecorder()
    await run_agent(
        run_id=store.create_run(project),
        project_id=project,
        user_message="go",
        provider=FakeProvider([turn("", *calls), turn("done")]),
        tools=guard_tools(default_tools(), store, settings),
        project=state,
        emit=emit,
    )
    return emit


def _statuses(emit: EventRecorder) -> list[str]:
    return [p["status"] for t, p in emit.events if t == "step.finished"]


@pytest.mark.requirement("SETTINGS-005.S1")
async def test_ask_mode_blocks_a_mutation_and_creates_no_revision() -> None:
    store, state = Store(), InMemoryProjectState()
    project = store.create_project("P").id
    emit = await _run(
        store, project, Settings(autonomy="ask"), state, ToolCall("c1", "add_part", LEG)
    )
    finished = next(p for t, p in emit.events if t == "step.finished")
    assert finished["status"] == "error" and finished["error"].startswith(
        "approval_required:"
    )
    assert state.revisions == [] and "revision.created" not in emit.types


@pytest.mark.requirement("SETTINGS-005.S2")
async def test_an_approval_covers_exactly_one_run(tmp_path) -> None:
    app = make_app(tmp_path)
    store, state = app.state.store, InMemoryProjectState()
    settings = Settings(autonomy="ask")
    async with client_for(app) as c:
        project = await new_project(c)
        granted = await c.post(f"/api/projects/{project}/approvals")
    assert granted.status_code == 201
    first = await _run(
        store,
        project,
        settings,
        state,
        ToolCall("c1", "add_part", LEG),
        ToolCall("c2", "add_part", LEG),
    )
    second = await _run(
        store, project, settings, state, ToolCall("c3", "add_part", LEG)
    )
    assert _statuses(first) == ["ok", "ok"]
    assert _statuses(second) == ["error"]
    assert len(state.revisions) == 2


@pytest.mark.requirement("SETTINGS-005.S3")
async def test_reads_and_agentic_mode_are_never_blocked() -> None:
    store, state = Store(), InMemoryProjectState()
    project = store.create_project("P").id
    read = await _run(
        store,
        project,
        Settings(autonomy="ask"),
        state,
        ToolCall("c1", "get_project_summary", {}),
    )
    write = await _run(
        store,
        project,
        Settings(autonomy="agentic"),
        state,
        ToolCall("c2", "add_part", LEG),
    )
    assert _statuses(read) == ["ok"] and _statuses(write) == ["ok"]


def test_every_furniture_edit_tool_is_guarded() -> None:
    from src.agent.furniture_tools import furniture_tools
    from src.settings.autonomy import MUTATING_TOOLS

    assert {t.name for t in furniture_tools()} <= MUTATING_TOOLS
