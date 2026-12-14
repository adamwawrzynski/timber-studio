"""The agent loop: provider turn -> tool calls -> observations, emitting contract events."""

import asyncio
import inspect
import time
from collections.abc import Callable
from typing import Any

from src.agent.ports import ProjectState
from src.agent.providers.base import LLMProvider
from src.agent.tools import Tool, ToolContext
from src.agent.types import Budget, ChatMessage, RunResult, ToolCall, ToolResult

Emit = Callable[[str, dict[str, Any]], object]


async def run_agent(
    *,
    run_id: str,
    project_id: str,
    user_message: str,
    provider: LLMProvider,
    tools: list[Tool],
    project: ProjectState,
    emit: Emit,
    budget: Budget = Budget(),  # noqa: B008 - frozen dataclass
    cancelled: Callable[[], bool] = lambda: False,
) -> RunResult:
    registry = {t.name: t for t in tools}
    specs = [t.spec() for t in tools]
    messages = [ChatMessage("user", user_message)]
    usage = {"input_tokens": 0, "output_tokens": 0, "iterations": 0, "tool_calls": 0}
    counters = {"msg": 0, "step": 0}
    result: RunResult | None = None

    def finish(status: str, error: str | None = None) -> RunResult:
        nonlocal result
        if result is None:
            emit(
                "run.finished", {"status": status, "error": error, "usage": dict(usage)}
            )
            result = RunResult(status, error)  # type: ignore[arg-type]
        return result

    async def execute(call: ToolCall) -> ToolResult:
        counters["step"] += 1
        step_id = f"step-{counters['step']}"
        usage["tool_calls"] += 1
        emit(
            "step.started",
            {
                "step_id": step_id,
                "kind": "tool",
                "name": call.name,
                "phase": None,
                "input": call.input,
            },
        )
        started = time.monotonic()

        def close(status: str, output: dict[str, Any], error: str | None) -> None:
            emit(
                "step.finished",
                {
                    "step_id": step_id,
                    "status": status,
                    "output": output,
                    "duration_ms": int((time.monotonic() - started) * 1000),
                    "error": error,
                },
            )

        ctx = ToolContext(project=project, run_id=run_id)
        try:
            tool = registry.get(call.name)
            if tool is None:
                raise LookupError(f"unknown tool: {call.name}")
            output = tool.run(tool.input_model.model_validate(call.input), ctx)
            if inspect.isawaitable(output):
                output = await output
        except asyncio.CancelledError:
            close("error", {}, "cancelled")
            raise
        except Exception as exc:  # noqa: BLE001 - tool failures are observations, not crashes
            message = str(exc) or type(exc).__name__
            close("error", {"error": message}, message)
            return ToolResult(call.id, {"error": message}, is_error=True)
        close("ok", output, None)
        if ctx.revision is not None:
            emit(
                "revision.created",
                {
                    "revision_id": ctx.revision.id,
                    "number": ctx.revision.number,
                    "summary": ctx.revision.summary,
                    "step_id": step_id,
                    "parts_changed": ctx.parts_changed,
                },
            )
        return ToolResult(call.id, output)

    try:
        while True:
            if cancelled():
                return finish("cancelled")
            if usage["iterations"] >= budget.max_iterations:
                return finish("budget_exceeded")
            usage["iterations"] += 1
            chunks: list[str] = []
            message_id = f"msg-{counters['msg'] + 1}"

            def on_text(
                chunk: str, message_id: str = message_id, chunks: list[str] = chunks
            ) -> None:
                chunks.append(chunk)
                emit("assistant.delta", {"message_id": message_id, "text": chunk})

            turn = await provider.complete(messages, specs, on_text)
            usage["input_tokens"] += turn.usage.input_tokens
            usage["output_tokens"] += turn.usage.output_tokens
            if turn.text:
                counters["msg"] += 1
                if not chunks:
                    on_text(turn.text)
                emit(
                    "assistant.message",
                    {"message_id": message_id, "text": "".join(chunks)},
                )
            messages.append(ChatMessage("assistant", turn.text, list(turn.tool_calls)))
            if not turn.tool_calls:
                return finish("completed")
            results = []
            for call in turn.tool_calls:
                if cancelled():
                    return finish("cancelled")
                if usage["tool_calls"] >= budget.max_tool_calls:
                    return finish("budget_exceeded")
                results.append(await execute(call))
            messages.append(ChatMessage("tool", tool_results=results))
    except asyncio.CancelledError:
        finish("cancelled")
        raise
    except Exception as exc:  # noqa: BLE001 - only the class name leaves the loop
        return finish("failed", type(exc).__name__)
