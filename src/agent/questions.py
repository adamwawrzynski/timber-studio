"""ask_user: the agent asks the user a blocking question; no LLM call or extra budget while it waits."""

import asyncio
from typing import Any

from pydantic import BaseModel, Field

from src.agent.tools import Tool, ToolContext

DEFAULT_TIMEOUT_S = 3600.0


class QuestionBroker:
    """One pending question per run, completed by the HTTP answer endpoint."""

    def __init__(self) -> None:
        self._waiting: dict[str, asyncio.Future[str]] = {}

    async def wait(self, run_id: str) -> str:
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        self._waiting[run_id] = future
        try:
            return await future
        finally:
            self._waiting.pop(run_id, None)

    def is_waiting(self, run_id: str) -> bool:
        return run_id in self._waiting

    def answer(self, run_id: str, text: str) -> bool:
        future = self._waiting.get(run_id)
        if future is None or future.done():
            return False
        future.set_result(text)
        return True


class _Ask(BaseModel):
    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list, max_length=8)


def ask_user_tool(broker: QuestionBroker, timeout_s: float = DEFAULT_TIMEOUT_S) -> Tool:
    async def run(args: _Ask, ctx: ToolContext) -> dict[str, Any]:
        try:
            async with asyncio.timeout(timeout_s):
                return {"answer": await broker.wait(ctx.run_id)}
        except TimeoutError:
            raise TimeoutError("no answer was received") from None

    return Tool(
        "ask_user",
        "Ask the user one blocking question when you cannot continue without the answer; "
        "options are optional suggested answers. Use sparingly.",
        _Ask,
        run,
    )
