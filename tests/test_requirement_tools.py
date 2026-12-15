import pytest

from src.agent.loop import run_agent
from src.agent.requirement_tools import requirement_tools
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool, ToolContext
from src.agent.types import ToolCall
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn


def _setup() -> tuple[Store, str, str, dict[str, Tool]]:
    store = Store()
    project = store.create_project("P").id
    run = store.create_run(project)
    return store, project, run, {t.name: t for t in requirement_tools(store)}


def _call(tools: dict[str, Tool], name: str, run: str, **args: object) -> dict:
    tool = tools[name]
    ctx = ToolContext(project=InMemoryProjectState(), run_id=run)
    out = tool.run(tool.input_model.model_validate(args), ctx)
    assert not hasattr(out, "__await__")
    assert ctx.revision is None  # requirement tools never create revisions
    return out  # type: ignore[return-value]


@pytest.mark.requirement("REQUIREMENTS-003.S1")
def test_inferred_requirement_is_proposed() -> None:
    store, project, run, tools = _setup()
    out = _call(
        tools, "add_requirement", run, text="Must hold 20 kg", source="inferred"
    )
    stored = store.requirements.get(project, out["id"])
    assert (stored.status, stored.source, out["id"]) == (
        "proposed",
        "inferred",
        "REQ-001",
    )


@pytest.mark.requirement("REQUIREMENTS-003.S2")
def test_update_keeps_status_and_source() -> None:
    store, project, run, tools = _setup()
    _call(tools, "add_requirement", run, text="old", source="inferred")
    _call(tools, "update_requirement", run, id="REQ-001", text="new")
    stored = store.requirements.get(project, "REQ-001")
    assert (stored.text, stored.status, stored.source) == (
        "new",
        "proposed",
        "inferred",
    )


@pytest.mark.requirement("REQUIREMENTS-003.S3")
@pytest.mark.anyio
async def test_unknown_id_is_a_tool_error() -> None:
    store, project, run, _ = _setup()
    emit = EventRecorder()
    await run_agent(
        run_id=run,
        project_id=project,
        user_message="x",
        provider=FakeProvider(
            [
                turn(
                    "",
                    ToolCall(
                        "c1", "update_requirement", {"id": "REQ-009", "text": "x"}
                    ),
                ),
                turn("done"),
            ]
        ),
        tools=requirement_tools(store),
        project=InMemoryProjectState(),
        emit=emit,
    )
    finished = next(p for t, p in emit.events if t == "step.finished")
    assert finished["status"] == "error"
    assert store.requirements.list(project) == []


@pytest.mark.requirement("REQUIREMENTS-005.S1")
def test_get_requirements_flags_changes_since_revision() -> None:
    store, project, run, tools = _setup()
    _call(tools, "add_requirement", run, text="old one", source="user")
    _call(tools, "add_requirement", run, text="edited one", source="user")
    store.create_revision(project, run, "rev", [])
    store.requirements.update(project, "REQ-002", text="edited later")
    out = _call(tools, "get_requirements", run)
    assert {r["id"]: r["changed_since_revision"] for r in out["requirements"]} == {
        "REQ-001": False,
        "REQ-002": True,
    }
