from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.agent.preference_llm import (
    EXTRACTION_PROMPT,
    LLMPreferenceExtractor,
    extraction_model,
)
from src.agent.types import ToolCall
from src.app import create_default_app
from src.domain.models import Message
from tests.agent_fakes import FakeProvider, turn


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TIMBER_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("TIMBER_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-value")


@pytest.mark.requirement("PREFERENCES-006.S1")
def test_switch_off_builds_no_extractor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TIMBER_PREFERENCE_LEARNING", "off")
    assert create_default_app().state.preference_extractor is None
    monkeypatch.setenv("TIMBER_PREFERENCE_LEARNING", "on")
    assert create_default_app().state.preference_extractor is not None


@pytest.mark.requirement("PREFERENCES-006.S2")
def test_invalid_switch_is_rejected_without_echoing_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TIMBER_PREFERENCE_LEARNING", "maybe")
    with pytest.raises(ValueError) as err:
        create_default_app()
    assert "maybe" not in str(err.value)


@pytest.mark.requirement("PREFERENCES-006.S3")
def test_model_default_and_override() -> None:
    assert extraction_model("anthropic", "run-model", "my-model") == "my-model"
    assert extraction_model("anthropic", "run-model", None) == "claude-haiku-5-5"
    assert extraction_model("openai", "run-model", None) == "run-model"


@pytest.mark.requirement("PREFERENCES-006.S4")
def test_extraction_prompt_separates_evidence_from_data() -> None:
    low = EXTRACTION_PROMPT.lower()
    assert "user messages" in low and "only" in low
    assert "reference" in low and "data" in low


def _msg(i: str, role: str, text: str) -> Message:
    return Message(
        id=i,
        project_id="p",
        role=role,
        text=text,
        run_id=None,
        created_at=datetime.now(UTC),  # type: ignore[arg-type]
    )


@pytest.mark.requirement("PREFERENCES-005")
@pytest.mark.anyio
async def test_llm_extractor_parses_the_tool_call_and_drops_malformed_items() -> None:
    call = ToolCall(
        "c1",
        "propose_preferences",
        {
            "preferences": [
                {
                    "text": "builds in oak",
                    "category": "materials",
                    "explicit": True,
                    "message_id": "m1",
                },
                {
                    "text": "bad",
                    "category": "colour",
                    "explicit": True,
                    "message_id": "m1",
                },
            ]
        },
    )
    provider = FakeProvider([turn("", call)])
    extractor = LLMPreferenceExtractor(lambda: provider)
    found = await extractor.extract([_msg("m1", "user", "I build in oak")], [])
    assert [(c.text, c.explicit, c.message_id) for c in found] == [
        ("builds in oak", True, "m1")
    ]
    sent = provider.calls[0][0].text
    assert "m1" in sent and "I build in oak" in sent
