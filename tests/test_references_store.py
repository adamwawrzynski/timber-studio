import pytest
from pydantic import ValidationError

from src.domain.references import Fact
from src.store.sqlite import Store


def _add(store: Store, project: str, **kw):
    return store.references.create(
        project,
        kind=kw.pop("kind", "url"),
        url=kw.pop("url", "https://example.com/x"),
        use_for="style",
        status="fetched",
        facts=kw.pop("facts", []),
        **kw,
    )


@pytest.mark.requirement("REFERENCES-001.S1")
def test_ids_are_per_project_and_not_reused() -> None:
    store = Store()
    a, b = store.create_project("A").id, store.create_project("B").id
    first, _ = _add(store, a), _add(store, a)
    store.references.delete(a, first.id)
    _add(store, a)
    _add(store, b)
    assert [r.id for r in store.references.list(a)] == ["REF-002", "REF-003"]
    assert [r.id for r in store.references.list(b)] == ["REF-001"]


@pytest.mark.requirement("REFERENCES-001.S2")
def test_interpretation_never_alters_facts() -> None:
    store = Store()
    p = store.create_project("A").id
    ref = _add(
        store,
        p,
        facts=[
            Fact(label="Title", value="Oak table"),
            Fact(label="Size", value="12 bytes"),
        ],
        content_text="body",
    )
    store.references.set_interpretation(p, ref.id, "Looks like a trestle table", 0.6)
    after = store.references.set_interpretation(p, ref.id, "Trestle, oak", 0.8)
    assert after.facts == ref.facts
    assert (after.interpretation.text, after.interpretation.confidence) == (
        "Trestle, oak",
        0.8,
    )  # type: ignore[union-attr]
    assert after.untrusted is True
    with pytest.raises(ValidationError):
        store.references.set_interpretation(p, ref.id, "x", 1.5)
    assert store.references.get(p, ref.id).interpretation.confidence == 0.8  # type: ignore[union-attr]
