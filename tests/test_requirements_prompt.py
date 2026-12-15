import pytest

from src.agent.prompts import SYSTEM_PROMPT


@pytest.mark.requirement("REQUIREMENTS-005.S2")
def test_prompt_carries_the_requirement_rules() -> None:
    assert "get_requirements" in SYSTEM_PROMPT
    assert "add_requirement" in SYSTEM_PROMPT
    assert "REQ-" in SYSTEM_PROMPT and "summary" in SYSTEM_PROMPT


@pytest.mark.requirement("REFERENCES-006.S5")
def test_prompt_names_the_reference_trust_rule() -> None:
    low = SYSTEM_PROMPT.lower()
    assert "get_reference" in SYSTEM_PROMPT
    assert "untrusted" in low and "ignore" in low
