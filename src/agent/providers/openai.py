"""OpenAI Chat Completions adapter (non-streaming; optional extra `openai`)."""

import json
import logging
import os
from collections.abc import Callable
from typing import Any

from src.agent.providers.base import ImageResolver, ProviderUnavailable, attached_image
from src.agent.types import AssistantTurn, ChatMessage, ToolCall, ToolSpec, Usage

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-4.1-mini"


class OpenAIProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        client: Any = None,
        system: str | None = None,
        vision: bool = False,
        image_resolver: ImageResolver | None = None,
        reasoning_effort: str | None = None,
    ) -> None:
        self.model, self.system = model, system
        # Reasoning models (e.g. gpt-6-luna) reject function tools on Chat Completions unless this is "none";
        # models without reasoning (gpt-4.1-*) reject the parameter itself, so it is opt-in.
        self.reasoning_effort = (
            reasoning_effort or os.environ.get("TIMBER_REASONING_EFFORT") or None
        )
        self.vision, self.image_resolver = vision, image_resolver
        if client is None:
            key = api_key or os.environ.get("OPENAI_API_KEY")
            if not key:
                raise ProviderUnavailable("OPENAI_API_KEY is not set")
            try:
                import openai
            except ImportError:
                raise ProviderUnavailable(
                    "the 'openai' package is not installed"
                ) from None
            client = openai.AsyncOpenAI(api_key=key)
        self._client = client

    async def complete(
        self,
        messages: list[ChatMessage],
        tool_specs: list[ToolSpec],
        on_text: Callable[[str], None] | None = None,
    ) -> AssistantTurn:
        api_messages = [
            m
            for msg in messages
            for m in _to_api_messages(msg, self.vision, self.image_resolver)
        ]
        if self.system:
            api_messages.insert(0, {"role": "system", "content": self.system})
        request: dict[str, Any] = {"model": self.model, "messages": api_messages}
        if self.reasoning_effort:
            request["reasoning_effort"] = self.reasoning_effort
        if tool_specs:  # the API rejects an empty tools list
            request["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": s.name,
                        "description": s.description,
                        "parameters": s.input_schema,
                    },
                }
                for s in tool_specs
            ]
        logger.info(
            "openai request: model=%s messages=%d tools=%d",
            self.model,
            len(api_messages),
            len(tool_specs),
        )
        try:
            response = await self._client.chat.completions.create(**request)
        except Exception:
            # NotFoundError usually means a wrong model name or base URL; the SDK exception has the API's reason
            logger.exception("openai request failed (model=%s)", self.model)
            raise
        message = response.choices[0].message
        text = message.content or ""
        calls = [
            ToolCall(c.id, c.function.name, _parse_arguments(c.function.arguments))
            for c in message.tool_calls or []
        ]
        # shortcut: one delta per turn, upgrade to the SDK stream when latency matters
        if text and on_text:
            on_text(text)
        usage = Usage(response.usage.prompt_tokens, response.usage.completion_tokens)
        return AssistantTurn(text, calls, usage)


def _parse_arguments(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw)
    except ValueError:
        return {}
    # an empty input makes the loop's schema validation report the failure to the model
    return value if isinstance(value, dict) else {}


def _to_api_messages(
    message: ChatMessage, vision: bool = False, resolver: ImageResolver | None = None
) -> list[dict[str, Any]]:
    if message.role == "user":
        return [{"role": "user", "content": message.text}]
    if message.role == "tool":
        api_tool = [
            {
                "role": "tool",
                "tool_call_id": r.call_id,
                "content": json.dumps(r.output),
            }
            for r in message.tool_results
        ]
        # a tool message cannot carry an image, so it follows as a user message
        images = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:{img[0]};base64,{img[1]}"},
            }
            for r in message.tool_results
            if (img := attached_image(r.output, vision, resolver))
        ]
        if images:
            api_tool.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Image from the reference you just read:",
                        },
                        *images,
                    ],
                }
            )
        return api_tool
    api: dict[str, Any] = {"role": "assistant", "content": message.text or None}
    if message.tool_calls:
        api["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {"name": c.name, "arguments": json.dumps(c.input)},
            }
            for c in message.tool_calls
        ]
    return [api]
