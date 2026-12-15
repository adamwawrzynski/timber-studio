import base64
from collections.abc import Callable
from typing import Any, Protocol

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


ImageResolver = Callable[[str], tuple[str, bytes] | None]
"""Opaque `image_token` -> (media type, bytes). Tokens, not bytes, travel through events."""


def attached_image(
    output: dict[str, Any], vision: bool, resolver: ImageResolver | None
) -> tuple[str, str] | None:
    """(media type, base64 data) for a tool output that names an image, if the model can see it."""
    token = output.get("image_token")
    if not (vision and resolver and isinstance(token, str)):
        return None
    found = resolver(token)
    if found is None:
        return None
    return found[0], base64.b64encode(found[1]).decode()
