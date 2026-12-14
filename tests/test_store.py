from pathlib import Path

import pytest
from pydantic import ValidationError

from src.domain.models import Part
from src.store.sqlite import Store

USAGE = {"input_tokens": 0, "output_tokens": 0, "iterations": 1, "tool_calls": 0}


def delta(text: str = "x") -> dict:
    return {"message_id": "msg-1", "text": text}


def finished(status: str = "completed") -> dict:
    return {"status": status, "error": None, "usage": USAGE}


def part(pid: str) -> Part:
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=[10, 10, 10],
        position_mm=[0, 5, 0],
        material="oak",
        color="#c9a66b",
    )


@pytest.fixture
def store() -> Store:
    return Store(":memory:")


@pytest.fixture
def run_id(store: Store) -> str:
    return store.create_run(store.create_project("p").id)


@pytest.mark.requirement("BACKEND-API-002.S1")
def test_seq_is_gap_free_per_run(store: Store) -> None:
    pid = store.create_project("p").id
    a, b = store.create_run(pid), store.create_run(pid)
    for _ in range(3):
        store.append_event(a, "assistant.delta", delta())
    store.append_event(b, "assistant.delta", delta())
    for _ in range(2):
        store.append_event(a, "assistant.delta", delta())
    assert [e.seq for e in store.list_events(a)] == [1, 2, 3, 4, 5]
    assert [e.seq for e in store.list_events(b)] == [1]


@pytest.mark.requirement("BACKEND-API-002.S2")
def test_list_events_after(store: Store, run_id: str) -> None:
    for _ in range(5):
        store.append_event(run_id, "assistant.delta", delta())
    assert [e.seq for e in store.list_events(run_id, after=3)] == [4, 5]
    assert store.list_events(run_id, after=5) == []


@pytest.mark.requirement("BACKEND-API-002.S3")
def test_events_survive_reopen(tmp_path: Path) -> None:
    path = tmp_path / "t.db"
    s1 = Store(path)
    rid = s1.create_run(s1.create_project("p").id)
    s1.append_event(rid, "assistant.delta", delta("hi"))
    s1.append_event(rid, "run.finished", finished())
    before = s1.list_events(rid)
    s1.close()
    after = Store(path).list_events(rid)
    assert after == before
    assert [(e.type, e.ts) for e in after] == [(e.type, e.ts) for e in before]


@pytest.mark.requirement("BACKEND-API-002.S4")
def test_invalid_event_does_not_consume_seq(store: Store, run_id: str) -> None:
    with pytest.raises(ValidationError):
        store.append_event(run_id, "step.finished", {"status": "ok"})
    event = store.append_event(run_id, "assistant.delta", delta())
    assert event.seq == 1
    assert len(store.list_events(run_id)) == 1


@pytest.mark.requirement("BACKEND-API-002.S5")
def test_run_finished_closes_run(store: Store, run_id: str) -> None:
    store.append_event(run_id, "run.finished", finished("completed"))
    run = store.get_run(run_id)
    assert run is not None
    assert run.status == "completed"
    assert store.active_run_id(run.project_id) is None
    with pytest.raises(ValueError):
        store.append_event(run_id, "assistant.delta", delta())
    assert len(store.list_events(run_id)) == 1


@pytest.mark.requirement("BACKEND-API-003.S1")
def test_project_round_trip(store: Store) -> None:
    project = store.create_project("Plant stand")
    assert store.get_project(project.id) == project
    assert project.name == "Plant stand"
    assert store.get_project("nope") is None


@pytest.mark.requirement("BACKEND-API-003.S2")
def test_messages_oldest_first(store: Store, run_id: str) -> None:
    pid = store.create_project("p").id
    store.add_message(pid, "user", "hello")
    store.add_message(pid, "assistant", "hi", run_id=run_id)
    msgs = store.list_messages(pid)
    assert [(m.role, m.text, m.run_id) for m in msgs] == [
        ("user", "hello", None),
        ("assistant", "hi", run_id),
    ]


@pytest.mark.requirement("BACKEND-API-003.S6")
def test_runs_listed_oldest_first_per_project(store: Store) -> None:
    p1, p2 = store.create_project("a").id, store.create_project("b").id
    r1, r2 = store.create_run(p1), store.create_run(p1)
    store.create_run(p2)
    store.append_event(r1, "run.finished", finished())
    runs = store.list_runs(p1)
    assert [(r.run_id, r.status) for r in runs] == [(r1, "completed"), (r2, "running")]
    assert all(r.created_at for r in runs)
    assert store.active_run_id(p1) == r2
    assert store.running_run_ids().count(r2) == 1


@pytest.mark.requirement("BACKEND-API-003.S3")
def test_revision_numbers_are_per_project(store: Store) -> None:
    a, b = store.create_project("a").id, store.create_project("b").id
    assert store.current_revision(a) is None
    store.create_revision(a, None, "one", [])
    r2 = store.create_revision(a, None, "two", [])
    rb = store.create_revision(b, None, "one", [])
    assert (r2.number, rb.number) == (2, 1)
    current = store.current_revision(a)
    assert current is not None
    assert current.number == 2
    assert [r.number for r in store.list_revisions(a)] == [1, 2]


@pytest.mark.requirement("BACKEND-API-003.S4")
def test_part_ids_are_never_reused(store: Store) -> None:
    pid = store.create_project("p").id
    ids = [store.allocate_part_id(pid) for _ in range(3)]
    store.create_revision(pid, None, "without second", [part(ids[0]), part(ids[2])])
    assert ids == ["P-001", "P-002", "P-003"]
    assert store.allocate_part_id(pid) == "P-004"


@pytest.mark.requirement("BACKEND-API-003.S5")
def test_revisions_are_immutable_snapshots(store: Store) -> None:
    pid = store.create_project("p").id
    store.create_revision(pid, None, "one", [part("P-001")])
    store.create_revision(pid, None, "two", [part("P-001"), part("P-002")])
    first = store.get_revision(pid, 1)
    assert first is not None
    assert [p.id for p in first.parts] == ["P-001"]
    assert store.get_revision(pid, 9) is None
    summaries = store.list_revisions(pid)
    assert [s.parts_count for s in summaries] == [1, 2]


@pytest.mark.requirement("BACKEND-API-020.S1")
def test_append_event_to_unknown_run(store: Store) -> None:
    with pytest.raises(KeyError):
        store.append_event("nope", "assistant.delta", delta())
    assert store.list_events("nope") == []


@pytest.mark.requirement("BACKEND-API-020.S2")
def test_list_events_of_unknown_run_is_empty(store: Store) -> None:
    assert store.list_events("nope") == []
    assert store.list_events("nope", after=3) == []


@pytest.mark.requirement("BACKEND-API-023.S1")
def test_revision_for_unknown_project(store: Store) -> None:
    with pytest.raises(KeyError):
        store.create_revision("nope", None, "orphan", [])
    assert store.current_revision("nope") is None


@pytest.mark.requirement("BACKEND-API-023.S2")
def test_part_id_for_unknown_project(store: Store) -> None:
    with pytest.raises(KeyError):
        store.allocate_part_id("nope")
