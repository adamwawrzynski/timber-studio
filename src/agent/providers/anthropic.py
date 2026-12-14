"""Anthropic Messages API adapter (non-streaming; optional extra `anthropic`)."""

import json
import os
from collections.abc import Callable
from typing import Any

from src.agent.providers.base import ProviderUnavailable
from src.agent.types import AssistantTurn, ChatMessage, ToolCall, ToolSpec, Usage

DEFAULT_MODEL = "claude-sonnet-5-5"


class AnthropicProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        client: Any = None,
        system: str | None = None,
        max_tokens: int = 4096,
    ) -> None:
        self.model, self.system, self.max_tokens = model, system, max_tokens
        if client is None:
            key = api_key or os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise ProviderUnavailable("ANTHROPIC_API_KEY is not set")
            try:
                import anthropic
            except ImportError:
                raise ProviderUnavailable(
                    "the 'anthropic' package is not installed"
                ) from None
            client = anthropic.AsyncAnthropic(api_key=key)
        self._client = client

    async def complete(
        self,
        messages: list[ChatMessage],
        tool_specs: list[ToolSpec],
        on_text: Callable[[str], None] | None = None,
    ) -> AssistantTurn:
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [_to_api_message(m) for m in messages],
            "tools": [
                {
                    "name": s.name,
                    "description": s.description,
                    "input_schema": s.input_schema,
                }
                for s in tool_specs
            ],
        }
        if self.system:
            request["system"] = self.system
        response = await self._client.messages.create(**request)
        text = "".join(b.text for b in response.content if b.type == "text")
        calls = [
            ToolCall(b.id, b.name, dict(b.input))
            for b in response.content
            if b.type == "tool_use"
        ]
        # shortcut: one delta per turn, upgrade to the SDK stream when latency matters
        if text and on_text:
            on_text(text)
        usage = Usage(response.usage.input_tokens, response.usage.output_tokens)
        return AssistantTurn(text, calls, usage)


def _to_api_message(message: ChatMessage) -> dict[str, Any]:
    if message.role == "user":
        return {"role": "user", "content": message.text}
    if message.role == "tool":
        blocks = [
            {
                "type": "tool_result",
                "tool_use_id": r.call_id,
                "content": json.dumps(r.output),
                "is_error": r.is_error,
            }
            for r in message.tool_results
        ]
        return {"role": "user", "content": blocks}
    blocks = [{"type": "text", "text": message.text}] if message.text else []
    blocks += [
        {"type": "tool_use", "id": c.id, "name": c.name, "input": c.input}
        for c in message.tool_calls
    ]
    return {"role": "assistant", "content": blocks}
