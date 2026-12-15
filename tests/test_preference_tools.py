import pytest

from src.agent.preference_tools import preference_tools
from src.agent.testing import InMemoryProjectState
from src.agent.tools import ToolContext
from src.store.sqlite import Store


def _get(store: Store, **args: object) -> dict:
    (tool,) = preference_tools(store)
    ctx = ToolContext(project=InMemoryProjectState(), run_id="r1")
    out = tool.run(tool.input_model.model_validate(args), ctx)
    assert not hasattr(out, "__await__")
    assert ctx.revision is None  # preference tools never create revisions
    return out  # type: ignore[return-value]


@pytest.mark.requirement("PREFERENCES-003.S1")
def test_only_confirmed_preferences_are_visible() -> None:
    store = Store()
    store.preferences.create("likes oak", "materials", "user")
    store.preferences.create("likes pine", "materials", "inferred")
    out = _get(store)
    assert out == {
        "preferences": [
            {
                "id": "PREF-001",
                "text": "likes oak",
                "category": "materials",
                "source": "user",
            }
        ]
    }


@pytest.mark.requirement("PREFERENCES-003.S2")
def test_category_filter() -> None:
    store = Store()
    store.preferences.create("likes oak", "materials", "user")
    store.preferences.create("hand tools only", "tools", "user")
    out = _get(store, category="tools")
    assert [p["id"] for p in out["preferences"]] == ["PREF-002"]


@pytest.mark.requirement("PREFERENCES-003.S3")
def test_the_agent_has_no_write_tool_for_preferences() -> None:
    tools = preference_tools(Store())
    assert [t.name for t in tools] == ["get_preferences"]
    assert set(tools[0].input_model.model_fields) == {"category"}
