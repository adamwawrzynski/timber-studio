import base64
from types import SimpleNamespace
from typing import Any

import pytest

from src.agent.providers.anthropic import AnthropicProvider
from src.agent.providers.openai import OpenAIProvider
from src.agent.types import ChatMessage, ToolCall, ToolResult

pytestmark = pytest.mark.anyio

IMG = b"\x89PNG-image-bytes"
B64 = base64.b64encode(IMG).decode()
HISTORY = [
    ChatMessage("user", "look at the reference"),
    ChatMessage("assistant", "", [ToolCall("c1", "get_reference", {"id": "REF-001"})]),
    ChatMessage(
        "tool", tool_results=[ToolResult("c1", {"id": "REF-001", "image_token": "tok"})]
    ),
]


def resolver(token: str):
    return ("image/png", IMG) if token == "tok" else None


async def _anthropic(**kw: Any) -> dict[str, Any]:
    requests: list[dict[str, Any]] = []

    async def create(**request: Any) -> SimpleNamespace:
        requests.append(request)
        return SimpleNamespace(
            content=[], usage=SimpleNamespace(input_tokens=1, output_tokens=1)
        )

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    await AnthropicProvider(client=client, **kw).complete(HISTORY, [])
    return requests[0]


async def _openai(**kw: Any) -> dict[str, Any]:
    requests: list[dict[str, Any]] = []

    async def create(**request: Any) -> SimpleNamespace:
        requests.append(request)
        message = SimpleNamespace(content="ok", tool_calls=[])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
        )

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    await OpenAIProvider(client=client, **kw).complete(HISTORY, [])
    return requests[0]


@pytest.mark.requirement("REFERENCES-007.S1")
async def test_anthropic_gets_an_image_block() -> None:
    request = await _anthropic(vision=True, image_resolver=resolver)
    result = request["messages"][2]["content"][0]
    assert result["type"] == "tool_result"
    kinds = [b["type"] for b in result["content"]]
    assert kinds == ["text", "image"]
    assert result["content"][1]["source"] == {
        "type": "base64",
        "media_type": "image/png",
        "data": B64,
    }


@pytest.mark.requirement("REFERENCES-007.S2")
async def test_openai_gets_an_image_url_part_after_the_tool_message() -> None:
    request = await _openai(vision=True, image_resolver=resolver)
    roles = [m["role"] for m in request["messages"]]
    assert roles == ["user", "assistant", "tool", "user"]
    part = request["messages"][3]["content"][-1]
    assert part == {
        "type": "image_url",
        "image_url": {"url": f"data:image/png;base64,{B64}"},
    }


@pytest.mark.requirement("REFERENCES-007.S3")
async def test_no_vision_or_no_image_means_no_image_part() -> None:
    plain_a = await _anthropic()
    no_vision = await _anthropic(vision=False, image_resolver=resolver)
    missing = await _anthropic(vision=True, image_resolver=lambda token: None)
    assert plain_a == no_vision == missing
    assert B64 not in str(no_vision)
    openai_plain = await _openai(vision=False, image_resolver=resolver)
    assert [m["role"] for m in openai_plain["messages"]] == [
        "user",
        "assistant",
        "tool",
    ]
