import asyncio
import logging
from types import SimpleNamespace

import pytest

from src.agent.preference_learning import Candidate, learn_preferences
from src.agent.runner import make_runner
from src.agent.testing import EventRecorder
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn


class FakeExtractor:
    def __init__(self, candidates: list[Candidate] | Exception) -> None:
        self.candidates, self.seen = candidates, None

    async def extract(self, transcript, existing):  # type: ignore[no-untyped-def]
        self.seen = (transcript, existing)
        if isinstance(self.candidates, Exception):
            raise self.candidates
        return self.candidates


def _project(store: Store) -> tuple[str, str, str]:
    pid = store.create_project("P").id
    user = store.add_message(pid, "user", "I always build in oak")
    assistant = store.add_message(pid, "assistant", "Noted")
    return pid, user.id, assistant.id


def _cand(msg: str, text: str = "builds in oak", explicit: bool = True) -> Candidate:
    return Candidate(text=text, category="materials", explicit=explicit, message_id=msg)


@pytest.mark.requirement("PREFERENCES-005.S1")
@pytest.mark.anyio
async def test_explicit_statement_is_confirmed_at_once() -> None:
    store = Store()
    pid, user_id, _ = _project(store)
    await learn_preferences(store, FakeExtractor([_cand(user_id)]), pid)
    (pref,) = store.preferences.list()
    assert (pref.source, pref.status) == ("user", "confirmed")
    assert (pref.evidence.project_id, pref.evidence.message_id) == (pid, user_id)  # type: ignore[union-attr]


@pytest.mark.requirement("PREFERENCES-005.S2")
@pytest.mark.anyio
async def test_inferred_candidate_stays_proposed_and_invisible() -> None:
    from src.agent.preference_brief import build_brief
    from src.agent.preference_tools import preference_tools

    store = Store()
    pid, user_id, _ = _project(store)
    await learn_preferences(store, FakeExtractor([_cand(user_id, explicit=False)]), pid)
    (pref,) = store.preferences.list()
    assert (pref.source, pref.status) == ("inferred", "proposed")
    assert build_brief(store) == ""
    assert not store.preferences.confirmed_recent()
    assert preference_tools(store)[0].name == "get_preferences"


@pytest.mark.requirement("PREFERENCES-005.S3")
@pytest.mark.anyio
async def test_duplicates_including_removed_ones_are_not_stored() -> None:
    store = Store()
    pid, user_id, _ = _project(store)
    store.preferences.create("Builds  in OAK", "materials", "user")
    gone = store.preferences.create("hand tools only", "tools", "user")
    store.preferences.delete(gone.id)
    extractor = FakeExtractor([_cand(user_id), _cand(user_id, "Hand tools only")])
    await learn_preferences(store, extractor, pid)
    assert [p.text for p in store.preferences.list()] == ["Builds  in OAK"]


@pytest.mark.requirement("PREFERENCES-005.S4")
@pytest.mark.anyio
async def test_evidence_must_be_a_user_message_of_the_transcript() -> None:
    store = Store()
    pid, _, assistant_id = _project(store)
    extractor = FakeExtractor([_cand(assistant_id), _cand("no-such-id", "other")])
    await learn_preferences(store, extractor, pid)
    assert store.preferences.list() == []


@pytest.mark.requirement("PREFERENCES-005.S5")
@pytest.mark.anyio
async def test_extraction_failure_is_swallowed_and_logs_the_class_only(caplog) -> None:
    store = Store()
    pid, _, _ = _project(store)
    boom = FakeExtractor(RuntimeError("secret-key-sk-123"))
    with caplog.at_level(logging.WARNING):
        await learn_preferences(store, boom, pid)
    assert store.preferences.list() == []
    assert "RuntimeError" in caplog.text and "secret-key" not in caplog.text


def _ctx(project_id: str) -> SimpleNamespace:
    handle = SimpleNamespace(
        current_revision=lambda: None,
        allocate_part_id=lambda: "P-001",
        commit_revision=lambda s, p: None,
    )
    return SimpleNamespace(
        run_id="r1",
        project_id=project_id,
        user_message="hi",
        emit=EventRecorder(),
        cancelled=lambda: False,
        project=handle,
    )


async def _run_and_settle(provider: FakeProvider) -> list[str]:
    called: list[str] = []

    async def learn(project_id: str) -> None:
        called.append(project_id)

    await make_runner(lambda: provider, [], learn=learn)(_ctx("p1"))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return called


@pytest.mark.requirement("PREFERENCES-005.S6")
@pytest.mark.anyio
async def test_only_completed_runs_learn() -> None:
    assert await _run_and_settle(FakeProvider([turn("done")])) == ["p1"]
    assert await _run_and_settle(FakeProvider([RuntimeError("x")])) == []


@pytest.mark.requirement("PREFERENCES-005")
@pytest.mark.anyio
async def test_a_blank_candidate_is_skipped_without_losing_the_next_ones() -> None:
    store = Store()
    pid, user_id, _ = _project(store)
    extractor = FakeExtractor([_cand(user_id, "   "), _cand(user_id, "builds in oak")])
    await learn_preferences(store, extractor, pid)
    assert [p.text for p in store.preferences.list()] == ["builds in oak"]
