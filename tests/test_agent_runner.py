from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.ports import NewPart, PartNotFound
from src.agent.providers.base import ProviderUnavailable
from src.agent.providers.scripted import ScriptedProvider
from src.agent.runner import make_runner
from src.agent.state import HandleProjectState
from src.agent.testing import EventRecorder
from src.agent.types import AssistantTurn, Budget, ToolCall
from src.domain.models import Part, Revision

BOX = NewPart(
    name="Top",
    size_mm=[300, 20, 300],
    position_mm=[0, 700, 0],
    material="oak",
    color="#c9a66b",
)


def _part(pid: str) -> Part:
    return Part(
        id=pid,
        name="Leg",
        kind="box",
        size_mm=[40, 700, 40],
        position_mm=[0, 350, 0],
        material="oak",
        color="#c9a66b",
    )


class RecordingHandle:
    """ProjectHandle double: optional starting parts, records every call."""

    def __init__(self, parts: list[Part] | None = None) -> None:
        self.revisions: list[Revision] = []
        if parts:
            self.revisions.append(self._rev(1, "seed", parts))
        self.allocated: list[str] = []
        self.commits: list[tuple[str, list[Part]]] = []
        self._next = len(parts or []) + 1

    @staticmethod
    def _rev(number: int, summary: str, parts: list[Part]) -> Revision:
        return Revision(
            id=f"rev-{number}",
            number=number,
            run_id=None,
            summary=summary,
            parts=parts,
            created_at=datetime.now(UTC),
        )

    def current_revision(self) -> Revision | None:
        return self.revisions[-1] if self.revisions else None

    def allocate_part_id(self) -> str:
        pid = f"P-{self._next:03d}"
        self._next += 1
        self.allocated.append(pid)
        return pid

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision:
        self.commits.append((summary, list(parts)))
        rev = self._rev(len(self.revisions) + 1, summary, list(parts))
        self.revisions.append(rev)
        return rev


@pytest.mark.requirement("AGENT-LOOP-012.S1")
def test_add_part_commits_one_revision_through_the_handle() -> None:
    handle = RecordingHandle([_part("P-001")])
    part, revision = HandleProjectState(handle).add_part(
        BOX, run_id="r1", summary="add top"
    )
    assert handle.allocated == ["P-002"]
    assert len(handle.commits) == 1
    assert [p.id for p in handle.commits[0][1]] == ["P-001", "P-002"]
    assert part.id == "P-002"
    assert revision is handle.revisions[-1]


@pytest.mark.requirement("AGENT-LOOP-012.S2")
def test_remove_unknown_part_commits_nothing() -> None:
    handle = RecordingHandle([_part("P-001")])
    with pytest.raises(PartNotFound):
        HandleProjectState(handle).remove_part("P-999", run_id="r1", summary="x")
    assert handle.commits == []


def _ctx(handle: RecordingHandle, emit: EventRecorder) -> SimpleNamespace:
    return SimpleNamespace(
        run_id="r1",
        project_id="p1",
        user_message="plant stand",
        emit=emit,
        cancelled=lambda: False,
        project=handle,
    )


@pytest.mark.requirement("AGENT-LOOP-012.S3")
@pytest.mark.anyio
async def test_make_runner_drives_run_agent_through_the_context() -> None:
    handle, emit = RecordingHandle(), EventRecorder()
    runner = make_runner(ScriptedProvider.plant_stand, default_tools())
    await runner(_ctx(handle, emit))
    assert "run.started" not in emit.types
    assert emit.types[-1] == "run.finished"
    assert emit.events[-1][1]["status"] == "completed"
    assert len(handle.commits) == emit.types.count("revision.created") >= 4


@pytest.mark.requirement("AGENT-LOOP-012.S4")
@pytest.mark.anyio
async def test_unavailable_provider_fails_the_run_not_the_runner() -> None:
    def factory() -> ScriptedProvider:
        raise ProviderUnavailable("missing sk-secret-key")

    emit = EventRecorder()
    await make_runner(factory, default_tools())(_ctx(RecordingHandle(), emit))
    assert emit.types == ["run.finished"]
    payload = emit.events[0][1]
    assert payload["status"] == "failed"
    assert payload["error"] == "ProviderUnavailable"
    assert "sk-secret-key" not in repr(emit.events)


@pytest.mark.requirement("AGENT-LOOP-036.S1")
@pytest.mark.anyio
async def test_default_budget_applies_without_an_explicit_one() -> None:
    forever = ScriptedProvider(
        [
            AssistantTurn("", [ToolCall("", "get_project_summary", {})])
            for _ in range(Budget().max_iterations + 2)
        ]
    )
    emit = EventRecorder()
    await make_runner(lambda: forever, default_tools())(_ctx(RecordingHandle(), emit))
    finished = emit.events[-1][1]
    assert finished["status"] == "budget_exceeded"
    assert finished["usage"]["iterations"] == Budget().max_iterations


@pytest.mark.requirement("AGENT-LOOP-036.S2")
@pytest.mark.anyio
async def test_other_factory_errors_propagate() -> None:
    def factory() -> ScriptedProvider:
        raise RuntimeError("boom")

    emit = EventRecorder()
    with pytest.raises(RuntimeError):
        await make_runner(factory, default_tools())(_ctx(RecordingHandle(), emit))
    assert emit.events == []
