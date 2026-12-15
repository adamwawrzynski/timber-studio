"""Adapter from the backend's RunContext to run_agent."""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from src.agent.loop import run_agent
from src.agent.ports import CompletionGate
from src.agent.providers.base import LLMProvider, ProviderUnavailable
from src.agent.state import HandleProjectState, ProjectHandle
from src.agent.tools import Tool
from src.agent.types import Budget


class RunContextLike(Protocol):
    run_id: str
    project_id: str
    user_message: str
    emit: Callable[[str, dict[str, Any]], object]
    cancelled: Callable[[], bool]
    project: ProjectHandle


def make_runner(
    provider_factory: Callable[[], LLMProvider],
    tools: list[Tool],
    budget: Budget | Callable[[], Budget] | None = None,
    gate: CompletionGate | None = None,
    plan_check: Callable[[str, str], str | None] | None = None,
) -> Callable[[Any], Awaitable[None]]:
    async def runner(ctx: RunContextLike) -> None:
        try:
            provider = (
                provider_factory()
            )  # built per run so a missing key fails the run, not the app
        except ProviderUnavailable:
            usage = {
                "input_tokens": 0,
                "output_tokens": 0,
                "iterations": 0,
                "tool_calls": 0,
            }
            ctx.emit(
                "run.finished",
                {"status": "failed", "error": "ProviderUnavailable", "usage": usage},
            )
            return
        await run_agent(
            run_id=ctx.run_id,
            project_id=ctx.project_id,
            user_message=ctx.user_message,
            provider=provider,
            tools=tools,
            project=HandleProjectState(ctx.project),
            emit=ctx.emit,
            budget=(budget() if callable(budget) else budget)
            or Budget(),  # callable: read live limits per run
            cancelled=ctx.cancelled,
            gate=gate,
            plan_check=plan_check,
        )

    return runner
