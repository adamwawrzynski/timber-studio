from types import SimpleNamespace

import pytest

from src.agent.preference_brief import BRIEF_HEADER, build_brief
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.runner import make_runner
from src.agent.testing import EventRecorder
from src.store.sqlite import Store
from tests.agent_fakes import FakeProvider, turn


async def _first_message(store: Store, message: str) -> str:
    provider = FakeProvider([turn("done")])
    handle = SimpleNamespace(
        current_revision=lambda: None,
        allocate_part_id=lambda: "P-001",
        commit_revision=lambda s, p: None,
    )
    ctx = SimpleNamespace(
        run_id="r1",
        project_id="p1",
        user_message=message,
        emit=EventRecorder(),
        cancelled=lambda: False,
        project=handle,
    )
    runner = make_runner(lambda: provider, [], brief=lambda: build_brief(store))
    await runner(ctx)
    return provider.calls[0][0].text


@pytest.mark.requirement("PREFERENCES-004.S1")
@pytest.mark.anyio
async def test_confirmed_preferences_are_prepended() -> None:
    store = Store()
    store.preferences.create("always builds in oak", "materials", "user")
    store.preferences.create("secretly likes pine", "materials", "inferred")
    first = await _first_message(store, "Design a shelf")
    assert first.startswith(BRIEF_HEADER)
    assert "PREF-001 [materials] always builds in oak" in first
    assert "pine" not in first
    assert first.endswith("\n\nDesign a shelf")


@pytest.mark.requirement("PREFERENCES-004.S2")
@pytest.mark.anyio
async def test_no_preferences_no_block() -> None:
    assert await _first_message(Store(), "Design a shelf") == "Design a shelf"


@pytest.mark.requirement("PREFERENCES-004.S3")
def test_brief_is_capped_and_most_recent_first() -> None:
    store = Store()
    for i in range(17):
        store.preferences.create(f"pref {i}", "style", "user")
    # make the very first one the most recently updated
    store.preferences.update("PREF-001", text="pref 0 edited")
    lines = build_brief(store).splitlines()
    assert lines[0] == BRIEF_HEADER
    pref_lines = [line for line in lines if line.startswith("PREF-")]
    assert len(pref_lines) == 15
    assert pref_lines[0].startswith("PREF-001")
    assert "2 more" in lines[-1] and "get_preferences" in lines[-1]


@pytest.mark.requirement("PREFERENCES-004.S4")
def test_prompt_carries_the_preference_rules() -> None:
    assert "get_preferences" in SYSTEM_PROMPT
    low = SYSTEM_PROMPT.lower()
    assert "requirement wins" in low or "requirement takes precedence" in low
    assert "PREF-" in SYSTEM_PROMPT
