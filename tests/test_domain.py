import pytest
from pydantic import ValidationError

from src.domain.events import AgentEvent, RunFinishedPayload
from src.domain.models import Part

PART = {
    "id": "P-001",
    "name": "Leg",
    "kind": "box",
    "size_mm": [40, 750, 40],
    "position_mm": [0, 375, 0],
    "material": "oak",
    "color": "#c9a66b",
}
TS = "2026-01-01T00:00:00Z"


@pytest.mark.requirement("BACKEND-API-001.S1")
def test_valid_part_gets_default_rotation() -> None:
    part = Part(**PART)
    assert part.rotation_deg == [0, 0, 0]


@pytest.mark.requirement("BACKEND-API-001.S2")
@pytest.mark.parametrize(
    "override",
    [
        {"size_mm": [0, 10, 10]},
        {"size_mm": [10, 10]},
        {"color": "red"},
        {"kind": "sphere"},
    ],
)
def test_invalid_part_is_rejected(override: dict) -> None:
    with pytest.raises(ValidationError):
        Part(**{**PART, **override})


@pytest.mark.requirement("BACKEND-API-001.S3")
def test_run_finished_payload_is_typed() -> None:
    usage = {"input_tokens": 1, "output_tokens": 2, "iterations": 1, "tool_calls": 0}
    event = AgentEvent(
        seq=1,
        run_id="r1",
        project_id="p1",
        ts=TS,
        type="run.finished",
        payload={"status": "completed", "error": None, "usage": usage},
    )
    assert isinstance(event.payload, RunFinishedPayload)
    assert event.payload.usage.tool_calls == 0
    assert event.model_dump(mode="json")["payload"]["status"] == "completed"


@pytest.mark.requirement("BACKEND-API-001.S4")
@pytest.mark.parametrize(
    ("event_type", "payload"),
    [
        ("run.exploded", {}),
        (
            "step.finished",
            {"status": "ok", "output": {}, "duration_ms": 1, "error": None},
        ),
        ("run.finished", {"status": "done", "error": None, "usage": {}}),
    ],
)
def test_unknown_type_or_bad_payload_is_rejected(
    event_type: str, payload: dict
) -> None:
    with pytest.raises(ValidationError):
        AgentEvent(
            seq=1, run_id="r1", project_id="p1", ts=TS, type=event_type, payload=payload
        )
