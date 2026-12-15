import pytest
from pydantic import ValidationError

from src.domain.preferences import Evidence
from src.store.sqlite import Store


@pytest.mark.requirement("PREFERENCES-001.S1")
def test_ids_are_global_and_not_reused() -> None:
    store = Store()
    store.preferences.create("one", "style", "user")
    second = store.preferences.create("two", "style", "user")
    store.preferences.delete(second.id)
    store.preferences.create("three", "style", "user")
    assert [p.id for p in store.preferences.list()] == ["PREF-001", "PREF-003"]


@pytest.mark.requirement("PREFERENCES-001.S2")
def test_source_decides_status_and_invalid_values_are_rejected() -> None:
    store = Store()
    user = store.preferences.create("likes oak", "materials", "user")
    inferred = store.preferences.create("likes simple joints", "style", "inferred")
    assert (user.status, inferred.status) == ("confirmed", "proposed")
    with pytest.raises(ValidationError):
        store.preferences.create("x", "colour", "user")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        store.preferences.create("   ", "style", "user")
    assert len(store.preferences.list()) == 2


@pytest.mark.requirement("PREFERENCES-001.S3")
def test_evidence_and_data_survive_reopening(tmp_path) -> None:
    path = tmp_path / "p.db"
    store = Store(path)
    store.preferences.create(
        "persist me", "tools", "inferred", Evidence(project_id="p1", message_id="m1")
    )
    store.close()
    (pref,) = Store(path).preferences.list()
    assert (pref.text, pref.status, pref.evidence) == (
        "persist me",
        "proposed",
        Evidence(project_id="p1", message_id="m1"),
    )
