"""Shared fakes for agent loop tests."""

from collections.abc import Callable

from pydantic import BaseModel

from src.agent.types import AssistantTurn, ChatMessage, ToolCall, ToolSpec, Usage


class FakeProvider:
    """Plays back a list of turns (or exceptions); records the messages it was called with."""

    def __init__(
        self,
        turns: list[AssistantTurn | Exception],
        chunks: list[list[str]] | None = None,
    ) -> None:
        self.turns = list(turns)
        self.chunks = chunks or []
        self.calls: list[list[ChatMessage]] = []

    async def complete(
        self,
        messages: list[ChatMessage],
        tool_specs: list[ToolSpec],
        on_text: Callable[[str], None] | None = None,
    ) -> AssistantTurn:
        self.calls.append(list(messages))
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        index = len(self.calls) - 1
        if on_text and index < len(self.chunks):
            for chunk in self.chunks[index]:
                on_text(chunk)
        return turn


def turn(text: str = "", *calls: ToolCall) -> AssistantTurn:
    return AssistantTurn(
        text=text, tool_calls=list(calls), usage=Usage(input_tokens=10, output_tokens=5)
    )


class NoInput(BaseModel):
    pass
