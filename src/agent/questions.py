"""ask_user: the agent asks the user a blocking question; no LLM call or extra budget while it waits."""

import asyncio
from typing import Any

from pydantic import BaseModel, Field

from src.agent.ports import NewPart
from src.agent.tools import Tool, ToolContext

DEFAULT_TIMEOUT_S = 3600.0
SKIP = (
    "__skip__"  # reserved answer: the user wants the agent to propose instead of asking
)
SKIPPED_INSTRUCTION = (
    "The user skipped the questions. Propose a design now, state your assumptions, and record each one with "
    'add_requirement (source "inferred").'
)


class QuestionBroker:
    """One pending question per run, completed by the HTTP answer endpoint."""

    def __init__(self) -> None:
        self._waiting: dict[str, asyncio.Future[str]] = {}
        self._skipped: set[str] = (
            set()
        )  # shortcut: never pruned, one id per skipped run

    async def wait(self, run_id: str) -> str:
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        self._waiting[run_id] = future
        try:
            return await future
        finally:
            self._waiting.pop(run_id, None)

    def is_waiting(self, run_id: str) -> bool:
        return run_id in self._waiting

    def is_skipped(self, run_id: str) -> bool:
        return run_id in self._skipped

    def answer(self, run_id: str, text: str) -> bool:
        future = self._waiting.get(run_id)
        if future is None or future.done():
            return False
        if text == SKIP:
            self._skipped.add(run_id)
        future.set_result(text)
        return True


class _Ask(BaseModel):
    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list, max_length=8)
    preview: list[NewPart] = Field(
        default_factory=list,
        max_length=20,
        description="parts shown as a ghost in the 3D view while the question is open; nothing is created",
    )


def ask_user_tool(broker: QuestionBroker, timeout_s: float = DEFAULT_TIMEOUT_S) -> Tool:
    async def run(args: _Ask, ctx: ToolContext) -> dict[str, Any]:
        try:
            async with asyncio.timeout(timeout_s):
                answer = await broker.wait(ctx.run_id)
                if answer == SKIP:
                    return {"answer": "skipped", "instruction": SKIPPED_INSTRUCTION}
                return {"answer": answer}
        except TimeoutError:
            raise TimeoutError("no answer was received") from None

    return Tool(
        "ask_user",
        "Ask the user one blocking question when you cannot continue without the answer; "
        "options are optional suggested answers; preview shows a proposed variant in the 3D view so the user can confirm it. "
        "Ask about every gap assess_readiness reports.",
        _Ask,
        run,
    )
