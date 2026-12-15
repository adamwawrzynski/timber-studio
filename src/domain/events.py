"""AgentEvent envelope and typed payloads (see docs/design/event-contract.md)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, SerializeAsAny, model_validator

StepKind = Literal["tool", "skill", "code", "check", "plan", "ask"]
StepStatus = Literal["ok", "error"]
Phase = Literal[
    "understand", "plan", "design", "verify", "diagnose", "redesign", "verify_again"
]
RunStatus = Literal["completed", "failed", "cancelled", "budget_exceeded"]


class _Payload(BaseModel):
    model_config = {"extra": "forbid"}


class RunStartedPayload(_Payload):
    user_message_id: str
    provider: Literal["scripted", "anthropic", "openai"]
    model: str


class AssistantDeltaPayload(_Payload):
    message_id: str
    text: str


class AssistantMessagePayload(_Payload):
    message_id: str
    text: str


class StepStartedPayload(_Payload):
    step_id: str
    kind: StepKind
    name: str
    phase: Phase | None
    input: dict[str, Any]
    decision_id: str | None = None  # absent in events stored before UI v2


class DecisionRecordedPayload(_Payload):
    decision_id: str
    text: str


class StepFinishedPayload(_Payload):
    step_id: str
    status: StepStatus
    output: dict[str, Any]
    duration_ms: int
    error: str | None
    revision_id: str | None = None  # absent in events stored before UI v2


class RevisionCreatedPayload(_Payload):
    revision_id: str
    number: int
    summary: str
    step_id: str
    parts_changed: list[str]


class Usage(_Payload):
    input_tokens: int
    output_tokens: int
    iterations: int
    tool_calls: int


class RunFinishedPayload(_Payload):
    status: RunStatus
    error: str | None
    usage: Usage


EVENT_PAYLOADS: dict[str, type[BaseModel]] = {
    "run.started": RunStartedPayload,
    "assistant.delta": AssistantDeltaPayload,
    "assistant.message": AssistantMessagePayload,
    "step.started": StepStartedPayload,
    "step.finished": StepFinishedPayload,
    "revision.created": RevisionCreatedPayload,
    "decision.recorded": DecisionRecordedPayload,
    "run.finished": RunFinishedPayload,
}


class AgentEvent(BaseModel):
    seq: int
    run_id: str
    project_id: str
    ts: datetime
    type: Literal[
        "run.started",
        "assistant.delta",
        "assistant.message",
        "step.started",
        "step.finished",
        "revision.created",
        "decision.recorded",
        "run.finished",
    ]
    payload: SerializeAsAny[BaseModel]

    @model_validator(mode="before")
    @classmethod
    def _typed_payload(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("payload"), dict):
            model = EVENT_PAYLOADS.get(data.get("type"))  # type: ignore[arg-type]
            if model is not None:
                data = {**data, "payload": model.model_validate(data["payload"])}
        return data
