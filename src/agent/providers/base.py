from collections.abc import Callable
from typing import Protocol

from src.agent.types import AssistantTurn, ChatMessage, ToolSpec


class ProviderUnavailable(Exception):
    """The provider cannot be used (missing key or package). Never carries secrets."""


class LLMProvider(Protocol):
    async def complete(
        self,
        messages: list[ChatMessage],
        tool_specs: list[ToolSpec],
        on_text: Callable[[str], None] | None = None,
    ) -> AssistantTurn: ...
