"""The agent loop: provider turn -> tool calls -> observations, emitting contract events."""

import asyncio
import inspect
import logging
import time
from collections.abc import Callable
from typing import Any

from src.agent.context import trim_history
from src.agent.ports import CompletionGate, GateOutcome, ProjectState
from src.agent.providers.base import LLMProvider
from src.agent.tools import Tool, ToolContext
from src.agent.types import Budget, ChatMessage, RunResult, ToolCall, ToolResult
from src.domain.events import Phase
from src.verify.models import Verdict

logger = logging.getLogger(__name__)

MAX_PLAN_REMINDERS = 2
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
    plan_check: Callable[[str, str], str | None] | None = None,
) -> RunResult:
    registry = {t.name: t for t in tools}
    specs = [t.spec() for t in tools]
    messages = [ChatMessage("user", user_message)]
    usage = {"input_tokens": 0, "output_tokens": 0, "iterations": 0, "tool_calls": 0}
    counters = {
        "msg": 0,
        "step": 0,
        "revisions": 0,
        "repairs": 0,
        "decision": 0,
        "plan": 0,
        "trimmed_at": 0,  # iteration of the last trim
        "prompt_tokens": 0,  # prompt size of the last provider call (stale after a trim)
    }
    result: RunResult | None = None

    def finish(status: str, error: str | None = None) -> RunResult:
        nonlocal result
        if result is None:
            emit(
                "run.finished", {"status": status, "error": error, "usage": dict(usage)}
            )
            result = RunResult(status, error)  # type: ignore[arg-type]
        return result

    def phase_of(hint: Phase | None, gate_step: bool = False) -> Phase:
        # Derived from loop state only (AGENT-LOOP-100): a repair round renames every phase.
        if counters["repairs"] > 0:
            if gate_step or hint == "verify":
                return "verify_again"
            return "diagnose" if hint == "understand" else "redesign"
        return "verify" if gate_step else hint or "design"

    def open_step(
        kind: str,
        name: str,
        input: dict[str, Any],
        phase: Phase,
        decision_id: str | None = None,
    ) -> Callable[[str, dict[str, Any], str | None, str | None], None]:
        counters["step"] += 1
        step_id = f"step-{counters['step']}"
        emit(
            "step.started",
            {
                "step_id": step_id,
                "kind": kind,
                "name": name,
                "phase": phase,
                "input": input,
                "decision_id": decision_id,
            },
        )
        started = time.monotonic()

        def close(
            status: str,
            output: dict[str, Any],
            error: str | None,
            revision_id: str | None = None,
        ) -> None:
            emit(
                "step.finished",
                {
                    "step_id": step_id,
                    "status": status,
                    "output": output,
                    "duration_ms": int((time.monotonic() - started) * 1000),
                    "error": error,
                    "revision_id": revision_id,
                },
            )

        return close

    async def execute(call: ToolCall, decision_id: str | None) -> ToolResult:
        usage["tool_calls"] += 1
        tool = registry.get(call.name)
        close = open_step(
            "ask"
            if call.name == "ask_user"
            else "plan"
            if tool and tool.phase == "plan"
            else "tool",
            call.name,
            call.input,
            phase_of(tool.phase if tool else None),
            decision_id,
        )
        step_id = f"step-{counters['step']}"
        ctx = ToolContext(project=project, run_id=run_id)
        try:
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
        close("ok", output, None, ctx.revision.id if ctx.revision else None)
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
        close = open_step("check", "verify_design", {}, phase_of(None, gate_step=True))
        try:
            outcome = await gate.check(project)
        except asyncio.CancelledError:
            close("error", {}, "cancelled")
            raise
        except Exception as exc:  # noqa: BLE001 - a crashing gate must not crash the run
            close("error", {"error": type(exc).__name__}, type(exc).__name__)
            return None
        checked = project.current_revision()
        close("ok", outcome.report, None, checked.id if checked else None)
        return outcome

    try:
        while True:
            if cancelled():
                return finish("cancelled")
            if usage["iterations"] >= budget.max_iterations:
                return finish("budget_exceeded")
            usage["iterations"] += 1
            # Trim in one go, then leave the prefix alone until the next limit, so the provider's prompt cache stays warm.
            if (
                usage["iterations"] - counters["trimmed_at"] > budget.max_context_turns
                or counters["prompt_tokens"] >= budget.max_context_tokens
            ):
                trim_history(messages)
                counters["trimmed_at"] = usage["iterations"] - 1
                counters["prompt_tokens"] = 0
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
            counters["prompt_tokens"] = turn.usage.input_tokens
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
                # Unfinished plan steps send the model back to work (twice at most), before the verification gate.
                if (
                    plan_check
                    and counters["plan"] < MAX_PLAN_REMINDERS
                    and (open_steps := plan_check(run_id, project_id))
                ):
                    counters["plan"] += 1
                    messages.append(ChatMessage("user", open_steps))
                    continue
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
            decision_id = None
            if turn.text:  # the model's own words before acting are the recorded "why"
                counters["decision"] += 1
                decision_id = f"dec-{counters['decision']}"
                emit(
                    "decision.recorded", {"decision_id": decision_id, "text": turn.text}
                )
            results = []
            for call in turn.tool_calls:
                if cancelled():
                    return finish("cancelled")
                if usage["tool_calls"] >= budget.max_tool_calls:
                    return finish("budget_exceeded")
                results.append(await execute(call, decision_id))
            messages.append(ChatMessage("tool", tool_results=results))
    except asyncio.CancelledError:
        finish("cancelled")
        raise
    except Exception as exc:
        logger.exception(
            "run %s failed", run_id
        )  # full traceback stays in the server log
        return finish("failed", type(exc).__name__)
