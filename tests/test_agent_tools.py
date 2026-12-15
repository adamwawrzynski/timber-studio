import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.ports import NewPart, PartNotFound
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import Tool, ToolContext
from src.agent.types import ToolCall
from src.domain.models import Part, Revision
from tests.agent_fakes import FakeProvider, turn

LEG = {
    "name": "Leg",
    "size_mm": [40, 750, 40],
    "position_mm": [0, 375, 0],
    "material": "oak",
    "color": "#c9a66b",
}


def _tool(name: str) -> Tool:
    return next(t for t in default_tools() if t.name == name)


@pytest.mark.requirement("AGENT-LOOP-004.S1")
@pytest.mark.anyio
async def test_add_part_creates_one_revision() -> None:
    state, emit = InMemoryProjectState(), EventRecorder()
    provider = FakeProvider([turn("", ToolCall("c1", "add_part", LEG)), turn("done")])
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="leg please",
        provider=provider,
        tools=default_tools(),
        project=state,
        emit=emit,
    )
    assert emit.types[:3] == ["step.started", "step.finished", "revision.created"]
    finished, created = emit.events[1][1], emit.events[2][1]
    assert finished["output"]["part_id"] == "P-001"
    assert created["step_id"] == finished["step_id"]
    assert created["parts_changed"] == ["P-001"]
    assert emit.types.count("revision.created") == 1
    assert [p.id for p in state.revisions[-1].parts] == ["P-001"]


@pytest.mark.requirement("AGENT-LOOP-004.S2")
@pytest.mark.anyio
async def test_get_project_summary_is_read_only() -> None:
    state, emit = InMemoryProjectState(), EventRecorder()
    state.add_part(NewPart(**LEG), run_id="r0", summary="seed")
    provider = FakeProvider(
        [turn("", ToolCall("c1", "get_project_summary", {})), turn("done")]
    )
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="what do we have",
        provider=provider,
        tools=default_tools(),
        project=state,
        emit=emit,
    )
    assert "revision.created" not in emit.types
    (part,) = emit.events[1][1]["output"]["parts"]
    assert part["size_mm"] == [40, 750, 40]
    assert part["position_mm"] == LEG["position_mm"] and part["joints"] == 0
    assert len(state.revisions) == 1


@pytest.mark.requirement("AGENT-LOOP-004.S3")
def test_remove_unknown_part_raises_and_creates_no_revision() -> None:
    state = InMemoryProjectState()
    ctx = ToolContext(project=state, run_id="r1")
    tool = _tool("remove_part")
    with pytest.raises(PartNotFound):
        tool.run(tool.input_model(part_id="P-404"), ctx)
    assert state.revisions == []
    assert ctx.revision is None


class _RecordingState:
    """ProjectState double that records every call; has no other capability."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.part = Part(id="P-001", kind="box", **LEG)

    def current_parts(self) -> list[Part]:
        self.calls.append("current_parts")
        return [self.part]

    def add_part(
        self, spec: NewPart, *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        self.calls.append("add_part")
        return self.part, Revision(
            id="rev-1",
            number=1,
            run_id=run_id,
            summary=summary,
            parts=[self.part],
            created_at="2026-01-01T00:00:00Z",
        )  # type: ignore[arg-type]

    def remove_part(self, part_id: str, *, run_id: str, summary: str) -> Revision:
        self.calls.append("remove_part")
        return Revision(
            id="rev-2",
            number=2,
            run_id=run_id,
            summary=summary,
            parts=[],
            created_at="2026-01-01T00:00:00Z",
        )  # type: ignore[arg-type]


@pytest.mark.requirement("AGENT-LOOP-004.S4")
def test_tools_only_touch_the_port() -> None:
    state = _RecordingState()
    ctx = ToolContext(project=state, run_id="r1")
    for name, args in [
        ("add_part", LEG),
        ("get_project_summary", {}),
        ("remove_part", {"part_id": "P-001"}),
    ]:
        tool = _tool(name)
        tool.run(tool.input_model.model_validate(args), ctx)
    assert state.calls == ["add_part", "current_parts", "remove_part"]
