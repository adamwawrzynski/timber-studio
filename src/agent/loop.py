"""The agent loop: provider turn -> tool calls -> observations, emitting contract events."""

import asyncio
import inspect
import logging
import time
from collections.abc import Callable
from typing import Any

from src.agent.ports import CompletionGate, GateOutcome, ProjectState
from src.agent.providers.base import LLMProvider
from src.agent.tools import Tool, ToolContext
from src.agent.types import Budget, ChatMessage, RunResult, ToolCall, ToolResult
from src.verify.models import Verdict

logger = logging.getLogger(__name__)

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
    gate: CompletionGate | None = None,
) -> RunResult:
    registry = {t.name: t for t in tools}
    specs = [t.spec() for t in tools]
    messages = [ChatMessage("user", user_message)]
    usage = {"input_tokens": 0, "output_tokens": 0, "iterations": 0, "tool_calls": 0}
    counters = {"msg": 0, "step": 0, "revisions": 0, "repairs": 0}
    result: RunResult | None = None

    def finish(status: str, error: str | None = None) -> RunResult:
        nonlocal result
        if result is None:
            emit(
                "run.finished", {"status": status, "error": error, "usage": dict(usage)}
            )
            result = RunResult(status, error)  # type: ignore[arg-type]
        return result

    def open_step(
        kind: str, name: str, input: dict[str, Any]
    ) -> Callable[[str, dict[str, Any], str | None], None]:
        counters["step"] += 1
        step_id = f"step-{counters['step']}"
        emit(
            "step.started",
            {
                "step_id": step_id,
                "kind": kind,
                "name": name,
                "phase": None,
                "input": input,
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

        return close

    async def execute(call: ToolCall) -> ToolResult:
        usage["tool_calls"] += 1
        close = open_step("tool", call.name, call.input)
        step_id = f"step-{counters['step']}"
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
            logger.warning("run %s: tool %s failed: %s", run_id, call.name, message)
            close("error", {"error": message}, message)
            return ToolResult(call.id, {"error": message}, is_error=True)
        close("ok", output, None)
        if ctx.revision is not None:
            counters["revisions"] += 1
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

    async def run_gate(gate: CompletionGate) -> GateOutcome | None:
        close = open_step("check", "verify_design", {})
        try:
            outcome = await gate.check(project)
        except asyncio.CancelledError:
            close("error", {}, "cancelled")
            raise
        except Exception as exc:  # noqa: BLE001 - a crashing gate must not crash the run
            close("error", {"error": type(exc).__name__}, type(exc).__name__)
            return None
        close("ok", outcome.report, None)
        return outcome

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

            logger.info("run %s: provider turn %d", run_id, usage["iterations"])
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
                if gate is None or counters["revisions"] == 0:
                    return finish("completed")
                if cancelled():
                    return finish("cancelled")
                outcome = await run_gate(gate)
                if (
                    outcome is not None
                    and outcome.verdict == Verdict.REPAIR
                    and counters["repairs"] < gate.max_repair_rounds
                ):
                    counters["repairs"] += 1
                    messages.append(ChatMessage("user", outcome.feedback))
                    continue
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
    except Exception as exc:
        logger.exception(
            "run %s failed", run_id
        )  # full traceback stays in the server log
        return finish("failed", type(exc).__name__)
