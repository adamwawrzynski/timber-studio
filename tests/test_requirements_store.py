import pytest
from pydantic import ValidationError

from src.store.sqlite import Store


@pytest.mark.requirement("REQUIREMENTS-001.S1")
def test_ids_are_per_project_and_not_reused() -> None:
    store = Store()
    a, b = store.create_project("A").id, store.create_project("B").id
    store.requirements.create(a, "one", "must", "user")
    second = store.requirements.create(a, "two", "must", "user")
    store.requirements.delete(a, second.id)
    store.requirements.create(a, "three", "must", "user")
    store.requirements.create(b, "other", "must", "user")
    assert [r.id for r in store.requirements.list(a)] == ["REQ-001", "REQ-003"]
    assert [r.id for r in store.requirements.list(b)] == ["REQ-001"]


@pytest.mark.requirement("REQUIREMENTS-001.S2")
def test_source_decides_status_and_invalid_values_are_rejected() -> None:
    store = Store()
    p = store.create_project("A").id
    user = store.requirements.create(p, "user wants oak", "must", "user")
    inferred = store.requirements.create(p, "likely stable", "should", "inferred")
    assert (user.status, inferred.status) == ("confirmed", "proposed")
    with pytest.raises(ValidationError):
        store.requirements.create(p, "x", "urgent", "user")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        store.requirements.create(p, "   ", "must", "user")
    assert len(store.requirements.list(p)) == 2


def test_requirements_survive_reopening(tmp_path) -> None:
    path = tmp_path / "r.db"
    store = Store(path)
    p = store.create_project("A").id
    store.requirements.create(p, "persist me", "could", "reference")
    store.close()
    again = Store(path)
    assert [r.text for r in again.requirements.list(p)] == ["persist me"]
