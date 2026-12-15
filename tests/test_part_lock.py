"""Part locks: schema, store compatibility, harness enforcement and the lock endpoint (add-part-lock)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.ports import NewPart, PartLocked, PartNotFound
from src.agent.state import HandleProjectState
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.types import ToolCall
from src.domain.models import Part, Revision
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn
from tests.api_helpers import client_for, make_app, new_project

NEW = NewPart(
    name="Shelf",
    size_mm=[600, 18, 300],
    position_mm=[0, 400, 0],
    material="oak",
    color="#c9a66b",
)


def part(pid: str = "P-001", **kw: object) -> Part:
    base: dict[str, object] = {
        "id": pid,
        "name": "Leg",
        "kind": "box",
        "size_mm": [40, 750, 40],
        "position_mm": [0, 375, 0],
        "material": "oak",
        "color": "#c9a66b",
    }
    return Part(**(base | kw))  # type: ignore[arg-type]


@pytest.mark.requirement("BACKEND-API-044.S1")
def test_old_rows_default_to_unlocked_and_the_flag_round_trips() -> None:
    store = Store()
    pid = store.create_project("t").id
    old = {k: v for k, v in part().model_dump().items() if k != "locked"}
    store._db.execute(
        "INSERT INTO revisions VALUES (?, ?, 1, NULL, 'old', ?, ?)",
        ("rev-old", pid, json.dumps([old]), datetime.now(UTC).isoformat()),
    )
    assert store.get_revision(pid, 1).parts[0].locked is False  # type: ignore[union-attr]
    store.create_revision(pid, None, "locked", [part(locked=True)])
    assert store.get_revision(pid, 2).parts[0].locked is True  # type: ignore[union-attr]


class FakeHandle:
    def __init__(self, parts: list[Part]) -> None:
        self.revisions: list[Revision] = []
        self._parts = parts
        self._seq = 100

    def current_revision(self) -> Revision | None:
        return self.revisions[-1] if self.revisions else None

    def allocate_part_id(self) -> str:
        self._seq += 1
        return f"P-{self._seq}"

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision:
        rev = Revision(
            id=f"r{len(self.revisions) + 1}",
            number=len(self.revisions) + 1,
            run_id=None,
            summary=summary,
            parts=parts,
            created_at=datetime.now(UTC),
        )
        self.revisions.append(rev)
        return rev


def handle_state(parts: list[Part]) -> tuple[HandleProjectState, FakeHandle]:
    handle = FakeHandle(parts)
    handle.commit_revision("seed", parts)
    return HandleProjectState(handle), handle


def memory_state(parts: list[Part]) -> InMemoryProjectState:
    state = InMemoryProjectState()
    state.parts = list(parts)
    state._commit("r", "seed")
    return state


@pytest.mark.requirement("AGENT-LOOP-070.S2")
def test_update_part_is_guarded_and_validated() -> None:
    state = memory_state([part("P-001", locked=True), part("P-002")])
    n = len(state.revisions)
    with pytest.raises(PartLocked, match="P-001.*locked"):
        state.update_part("P-001", {"name": "x"}, run_id="r", summary="s")
    with pytest.raises(PartNotFound):
        state.update_part("P-999", {"name": "x"}, run_id="r", summary="s")
    with pytest.raises(ValueError):
        state.update_part("P-002", {"size_mm": [0, 1, 1]}, run_id="r", summary="s")
    with pytest.raises(ValueError):
        state.update_part("P-002", {"locked": False}, run_id="r", summary="s")
    with pytest.raises(ValueError):
        state.update_part("P-002", {"id": "P-009"}, run_id="r", summary="s")
    with pytest.raises(PartLocked):
        state.remove_part("P-001", run_id="r", summary="s")
    assert len(state.revisions) == n


@pytest.mark.requirement("AGENT-LOOP-070.S3")
def test_both_state_implementations_share_the_rules() -> None:
    seed = [part("P-001", locked=True), part("P-002")]
    handle_state_, handle = handle_state(seed)
    memory = memory_state(seed)
    for state in (handle_state_, memory):
        before = (
            len(handle.revisions) if state is handle_state_ else len(memory.revisions)
        )
        updated, rev = state.update_part(
            "P-002", {"name": "Renamed"}, run_id="r", summary="s"
        )
        assert updated.name == "Renamed" and rev.number == before + 1
        with pytest.raises(PartLocked):
            state.update_part("P-001", {"name": "x"}, run_id="r", summary="s")
        with pytest.raises(PartLocked):
            state.remove_part("P-001", run_id="r", summary="s")
        after = (
            len(handle.revisions) if state is handle_state_ else len(memory.revisions)
        )
        assert after == before + 1
    assert handle_state_.current_parts() == memory.current_parts()


@pytest.mark.requirement("AGENT-LOOP-070.S1")
@pytest.mark.anyio
async def test_remove_part_of_a_locked_part_fails_in_a_run() -> None:
    state, emit = InMemoryProjectState(), EventRecorder()
    state.add_part(NEW, run_id="r0", summary="seed")
    state.parts = [state.parts[0].model_copy(update={"locked": True})]
    state._commit("r0", "lock")
    revision = state.current_revision()
    provider = FakeProvider(
        [turn("", ToolCall("c1", "remove_part", {"part_id": "P-001"})), turn("done")]
    )
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="remove it",
        provider=provider,
        tools=default_tools(),
        project=state,
        emit=emit,
    )
    finished = emit.events[1][1]
    assert finished["status"] == "error"
    assert "P-001" in finished["error"] and "locked" in finished["error"]
    assert "revision.created" not in emit.types
    assert state.current_revision() == revision


@pytest.mark.requirement("BACKEND-API-043.S1")
@pytest.mark.anyio
async def test_locking_creates_a_revision_with_the_flag(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        r1 = store.create_revision(pid, None, "one", [part("P-001"), part("P-002")])
        locked = await client.post(
            f"/api/projects/{pid}/parts/P-002/lock", json={"locked": True}
        )
        unlocked = await client.post(
            f"/api/projects/{pid}/parts/P-002/lock", json={"locked": False}
        )
    body = locked.json()
    assert locked.status_code == 200
    assert (body["number"], body["summary"], body["run_id"]) == (2, "Lock P-002", None)
    assert [p["locked"] for p in body["parts"]] == [False, True]
    assert body["parts"][1] | {"locked": False} == r1.parts[1].model_dump()
    assert (unlocked.json()["number"], unlocked.json()["summary"]) == (
        3,
        "Unlock P-002",
    )
    assert unlocked.json()["parts"][1]["locked"] is False
    assert store.get_revision(pid, 1) == r1


@pytest.mark.requirement("BACKEND-API-043.S2")
@pytest.mark.anyio
async def test_asking_for_the_current_state_changes_nothing(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        store = app.state.store
        store.create_revision(
            pid, None, "one", [part("P-001"), part("P-002", locked=True)]
        )
        a = await client.post(
            f"/api/projects/{pid}/parts/P-001/lock", json={"locked": False}
        )
        b = await client.post(
            f"/api/projects/{pid}/parts/P-002/lock", json={"locked": True}
        )
    assert a.status_code == b.status_code == 200
    assert a.json()["number"] == b.json()["number"] == 1
    assert len(store.list_revisions(pid)) == 1


@pytest.mark.requirement("BACKEND-API-043.S3")
@pytest.mark.anyio
async def test_lock_unknown_targets_and_active_run(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    async with client_for(app) as client:
        pid = await new_project(client)
        empty = await new_project(client, "Empty")
        store = app.state.store
        store.create_revision(pid, None, "one", [part("P-001")])
        body = {"locked": True}
        codes = [
            (
                await client.post("/api/projects/nope/parts/P-001/lock", json=body)
            ).status_code,
            (
                await client.post(f"/api/projects/{empty}/parts/P-001/lock", json=body)
            ).status_code,
            (
                await client.post(f"/api/projects/{pid}/parts/P-999/lock", json=body)
            ).status_code,
        ]
        store.create_run(pid)
        codes.append(
            (
                await client.post(f"/api/projects/{pid}/parts/P-001/lock", json=body)
            ).status_code
        )
    assert codes == [404, 404, 404, 409]
    assert len(store.list_revisions(pid)) == 1
