import pytest

from src.agent.ports import NewPart, PartNotFound
from src.agent.testing import InMemoryProjectState

BOX = NewPart(
    name="Leg",
    size_mm=[40, 750, 40],
    position_mm=[0, 375, 0],
    material="oak",
    color="#c9a66b",
)


@pytest.mark.requirement("AGENT-LOOP-004")
def test_in_memory_state_allocates_ids_and_numbers_revisions() -> None:
    state = InMemoryProjectState()
    p1, r1 = state.add_part(BOX, run_id="r", summary="add leg")
    p2, r2 = state.add_part(BOX, run_id="r", summary="add leg 2")
    assert (p1.id, p2.id) == ("P-001", "P-002")
    assert (r1.number, r2.number) == (1, 2)
    r3 = state.remove_part("P-001", run_id="r", summary="drop")
    p3, _ = state.add_part(BOX, run_id="r", summary="again")
    assert r3.number == 3
    assert p3.id == "P-003"  # ids are never reused
    assert [p.id for p in state.current_parts()] == ["P-002", "P-003"]


@pytest.mark.requirement("AGENT-LOOP-004")
def test_in_memory_state_remove_unknown_part_raises_without_revision() -> None:
    state = InMemoryProjectState()
    with pytest.raises(PartNotFound):
        state.remove_part("P-999", run_id="r", summary="x")
    assert state.revisions == []


@pytest.mark.requirement("VERIFY-009.S4")
def test_project_state_exposes_the_current_revision() -> None:
    from datetime import UTC, datetime

    from src.agent.state import HandleProjectState
    from src.domain.models import Revision

    class Handle:
        def __init__(self) -> None:
            self.revision: Revision | None = None

        def current_revision(self) -> Revision | None:
            return self.revision

        def allocate_part_id(self) -> str:
            return "P-001"

        def commit_revision(self, summary: str, parts: list) -> Revision:
            self.revision = Revision(
                id="rev-1",
                number=1,
                run_id=None,
                summary=summary,
                parts=parts,
                created_at=datetime.now(UTC),
            )
            return self.revision

    handle = Handle()
    wrapped = HandleProjectState(handle)
    memory = InMemoryProjectState()
    assert wrapped.current_revision() is None
    assert memory.current_revision() is None
    wrapped.add_part(BOX, run_id="r", summary="leg")
    memory.add_part(BOX, run_id="r", summary="leg")
    assert wrapped.current_revision() is handle.revision
    assert memory.current_revision() is memory.revisions[-1]
