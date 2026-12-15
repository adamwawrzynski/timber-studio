"""Neutral value types shared by the loop, the providers and the tools."""

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    output: dict[str, Any]
    is_error: bool = False


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class AssistantTurn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)


@dataclass(frozen=True)
class Budget:
    max_iterations: int = 8
    max_tool_calls: int = 40
    max_context_turns: int = 8  # provider calls since the last trim
    max_context_tokens: int = 60_000  # prompt size of the last provider call


@dataclass(frozen=True)
class RunResult:
    status: Literal["completed", "failed", "cancelled", "budget_exceeded"]
    error: str | None = None
