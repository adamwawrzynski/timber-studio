"""move/resize/rename/set_material/duplicate and add_joint through the loop (AGENT-LOOP-080, 081)."""

from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.furniture_tools import furniture_tools
from src.agent.loop import run_agent
from src.agent.ports import NewPart
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from tests.agent_fakes import FakeProvider, turn

SHELF = NewPart(
    name="Shelf",
    size_mm=[600, 18, 300],
    position_mm=[0, 100, 0],
    material="oak",
    color="#c9a66b",
)
POST = NewPart(
    name="Post",
    size_mm=[100, 100, 100],
    position_mm=[0, 70, 0],
    material="oak",
    color="#c9a66b",
)
RAIL = NewPart(
    name="Rail",
    size_mm=[300, 20, 300],
    position_mm=[0, 10, 0],
    material="oak",
    color="#c9a66b",
)


def seeded(*specs: NewPart) -> InMemoryProjectState:
    state = InMemoryProjectState()
    for spec in specs:
        state.add_part(spec, run_id="seed", summary="seed")
    return state


async def call(
    state: InMemoryProjectState, name: str, args: dict[str, Any]
) -> tuple[EventRecorder, dict[str, Any]]:
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="go",
        provider=FakeProvider([turn("", ToolCall("c1", name, args)), turn("done")]),
        tools=[*default_tools(), *furniture_tools()],
        project=state,
        emit=emit,
    )
    return emit, emit.events[1][1]


@pytest.mark.requirement("AGENT-LOOP-080.S1")
@pytest.mark.anyio
async def test_move_part_absolute_relative_and_invalid() -> None:
    state = seeded(SHELF)
    await call(state, "move_part", {"part_id": "P-001", "position_mm": [10, 20, 30]})
    assert state.current_parts()[0].position_mm == [10, 20, 30]
    await call(state, "move_part", {"part_id": "P-001", "delta_mm": [5, 0, -5]})
    assert state.current_parts()[0].position_mm == [15, 20, 25]
    n = len(state.revisions)
    both = {"part_id": "P-001", "position_mm": [1, 1, 1], "delta_mm": [1, 1, 1]}
    _, finished_both = await call(state, "move_part", both)
    _, finished_none = await call(state, "move_part", {"part_id": "P-001"})
    assert finished_both["status"] == finished_none["status"] == "error"
    assert len(state.revisions) == n


@pytest.mark.requirement("AGENT-LOOP-080.S2")
@pytest.mark.anyio
async def test_resize_rename_and_set_material_change_only_their_fields() -> None:
    state = seeded(SHELF)
    before = state.current_parts()[0]
    await call(state, "resize_part", {"part_id": "P-001", "size_mm": [700, 18, 300]})
    resized = state.current_parts()[0]
    assert resized.size_mm == [700, 18, 300]
    assert resized.position_mm == before.position_mm and resized.name == before.name
    await call(state, "rename_part", {"part_id": "P-001", "name": "Top shelf"})
    assert state.current_parts()[0].name == "Top shelf"
    await call(state, "set_material", {"part_id": "P-001", "material": "pine"})
    assert (state.current_parts()[0].material, state.current_parts()[0].color) == (
        "pine",
        "#c9a66b",
    )
    await call(
        state,
        "set_material",
        {"part_id": "P-001", "material": "ash", "color": "#aabbcc"},
    )
    assert state.current_parts()[0].color == "#aabbcc"
    assert len(state.revisions) == 5
    n = len(state.revisions)
    _, bad = await call(
        state, "resize_part", {"part_id": "P-001", "size_mm": [0, 1, 1]}
    )
    assert bad["status"] == "error" and len(state.revisions) == n


@pytest.mark.requirement("AGENT-LOOP-080.S3")
@pytest.mark.anyio
async def test_duplicate_part_creates_a_pattern_in_one_revision() -> None:
    state = seeded(SHELF)
    state.parts = [state.parts[0].model_copy(update={"locked": True})]
    state._commit("seed", "lock")
    n = len(state.revisions)
    emit, finished = await call(
        state,
        "duplicate_part",
        {"part_id": "P-001", "count": 3, "offset_mm": [0, 200, 0]},
    )
    assert finished["status"] == "ok" and len(state.revisions) == n + 1
    copies = state.current_parts()[1:]
    assert [p.position_mm[1] for p in copies] == [300, 500, 700]
    assert [p.name for p in copies] == ["Shelf 2", "Shelf 3", "Shelf 4"]
    assert not any(p.locked or p.joints for p in copies)
    created = next(e for t, e in emit.events if t == "revision.created")
    assert created["parts_changed"] == [p.id for p in copies]
    for count in (0, 21):
        _, bad = await call(
            state,
            "duplicate_part",
            {"part_id": "P-001", "count": count, "offset_mm": [0, 1, 0]},
        )
        assert bad["status"] == "error"
    assert len(state.revisions) == n + 1


@pytest.mark.requirement("AGENT-LOOP-080.S4")
@pytest.mark.anyio
async def test_a_locked_part_cannot_be_moved_by_the_agent() -> None:
    state = seeded(SHELF)
    state.parts = [state.parts[0].model_copy(update={"locked": True})]
    state._commit("seed", "lock")
    n = len(state.revisions)
    emit, finished = await call(
        state, "move_part", {"part_id": "P-001", "position_mm": [1, 1, 1]}
    )
    assert finished["status"] == "error" and "locked" in finished["error"]
    assert "revision.created" not in emit.types
    assert len(state.revisions) == n


JOINT = {
    "part_id": "P-001",
    "with_part": "P-002",
    "kind": "tenon",
    "position_mm": [0, 20, 0],
    "axis": "y",
    "width_mm": 20,
    "length_mm": 40,
}


@pytest.mark.requirement("AGENT-LOOP-081.S1")
@pytest.mark.anyio
async def test_add_joint_records_a_mirrored_joint_in_one_revision() -> None:
    state = seeded(POST, RAIL)
    n = len(state.revisions)
    await call(state, "add_joint", JOINT)
    assert len(state.revisions) == n + 1
    post, rail = state.current_parts()
    assert [(j.id, j.role, j.with_part) for j in post.joints] == [
        ("J-001", "tenon", "P-002")
    ]
    assert [(j.id, j.role, j.with_part) for j in rail.joints] == [
        ("J-001", "mortise", "P-001")
    ]
    await call(state, "add_joint", {**JOINT, "kind": "dowel", "width_mm": 8})
    post, rail = state.current_parts()
    assert [(j.id, j.role) for j in post.joints][1] == ("J-002", "hole")
    assert [(j.id, j.role) for j in rail.joints][1] == ("J-002", "hole")
    assert len(state.revisions) == n + 2


@pytest.mark.requirement("AGENT-LOOP-081.S2")
@pytest.mark.anyio
async def test_add_joint_rejects_locked_unknown_and_identical_parts() -> None:
    state = seeded(POST, RAIL)
    state.parts = [state.parts[0], state.parts[1].model_copy(update={"locked": True})]
    state._commit("seed", "lock")
    n = len(state.revisions)
    for bad in (JOINT, {**JOINT, "with_part": "P-9"}, {**JOINT, "with_part": "P-001"}):
        _, finished = await call(state, "add_joint", bad)
        assert finished["status"] == "error"
    assert len(state.revisions) == n


@pytest.mark.requirement("AGENT-LOOP-081.S3")
@pytest.mark.anyio
async def test_removing_a_part_removes_its_joints_unless_the_partner_is_locked() -> (
    None
):
    state = seeded(POST, RAIL)
    await call(state, "add_joint", JOINT)
    _, finished = await call(state, "remove_part", {"part_id": "P-001"})
    assert finished["status"] == "ok"
    assert state.current_parts()[0].joints == []
    state = seeded(POST, RAIL)
    await call(state, "add_joint", JOINT)
    state.parts = [state.parts[0], state.parts[1].model_copy(update={"locked": True})]
    state._commit("seed", "lock")
    n = len(state.revisions)
    _, refused = await call(state, "remove_part", {"part_id": "P-001"})
    assert refused["status"] == "error" and "P-002" in refused["error"]
    assert len(state.revisions) == n


@pytest.mark.anyio
async def test_update_part_changes_several_fields_in_one_revision() -> None:
    state = seeded(SHELF)
    n = len(state.revisions)
    _, finished = await call(
        state,
        "update_part",
        {
            "part_id": "P-001",
            "size_mm": [800, 18, 300],
            "color": "#112233",
            "name": "Top",
        },
    )
    part = state.current_parts()[0]
    assert (part.size_mm, part.color, part.name, part.material) == (
        [800, 18, 300],
        "#112233",
        "Top",
        "oak",
    )
    assert len(state.revisions) == n + 1 and finished["status"] != "error"
    _, empty = await call(state, "update_part", {"part_id": "P-001"})
    _, bad = await call(state, "update_part", {"part_id": "P-001", "kind": "cylinder"})
    assert empty["status"] == bad["status"] == "error"
    assert len(state.revisions) == n + 1


@pytest.mark.anyio
async def test_get_joints_lists_both_sides_and_filters_by_part() -> None:
    state = seeded(POST, RAIL)
    await call(
        state,
        "add_joint",
        {
            "part_id": "P-001",
            "with_part": "P-002",
            "kind": "dowel",
            "position_mm": [0, 40, 0],
            "axis": "y",
            "width_mm": 8,
            "length_mm": 40,
        },
    )
    n = len(state.revisions)
    _, all_joints = await call(state, "get_joints", {})
    _, one = await call(state, "get_joints", {"part_id": "P-002"})
    _, unknown = await call(state, "get_joints", {"part_id": "P-999"})
    assert [(j["part_id"], j["role"]) for j in all_joints["output"]["joints"]] == [
        ("P-001", "hole"),
        ("P-002", "hole"),
    ]
    assert one["output"]["joints"][0]["with_part"] == "P-001"
    assert one["output"]["joints"][0]["position_mm"] == [0, 40, 0]
    assert unknown["status"] == "error" and len(state.revisions) == n
