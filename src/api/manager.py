"""Run lifecycle: start, persist-then-publish events, guarantee termination, cancel."""

import asyncio
import logging
from datetime import datetime
from typing import Any

from src.api.runs import AgentRunner, RunContext, Settings
from src.domain.events import AgentEvent
from src.domain.models import Part, Revision
from src.store.sqlite import Store

logger = logging.getLogger(__name__)


class _Handle:
    """ProjectHandle bound to one project and one run."""

    def __init__(self, store: Store, project_id: str, run_id: str) -> None:
        self._store, self._project_id, self._run_id = store, project_id, run_id

    def current_revision(self) -> Revision | None:
        return self._store.current_revision(self._project_id)

    def allocate_part_id(self) -> str:
        return self._store.allocate_part_id(self._project_id)

    def commit_revision(self, summary: str, parts: list[Part]) -> Revision:
        return self._store.create_revision(
            self._project_id, self._run_id, summary, parts
        )


class RunManager:
    def __init__(
        self,
        store: Store,
        settings: Settings,
        runner: AgentRunner | None,
        cancel_grace_s: float,
    ) -> None:
        self.store, self.settings, self.runner, self.cancel_grace_s = (
            store,
            settings,
            runner,
            cancel_grace_s,
        )
        self.subscribers: dict[str, set[asyncio.Queue[AgentEvent]]] = {}
        self._cancel: dict[str, asyncio.Event] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}

    # --- events -------------------------------------------------------------
    def emit(self, run_id: str, event_type: str, payload: dict[str, Any]) -> AgentEvent:
        event = self.store.append_event(
            run_id, event_type, payload
        )  # persist first, then publish
        if event_type == "assistant.message":
            self.store.add_message(
                event.project_id, "assistant", payload["text"], run_id
            )
        for queue in self.subscribers.get(run_id, ()):
            queue.put_nowait(event)
        return event

    def subscribe(self, run_id: str) -> asyncio.Queue[AgentEvent]:
        queue: asyncio.Queue[AgentEvent] = asyncio.Queue()
        self.subscribers.setdefault(run_id, set()).add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue[AgentEvent]) -> None:
        queues = self.subscribers.get(run_id, set())
        queues.discard(queue)
        if not queues:
            self.subscribers.pop(run_id, None)

    # --- lifecycle ----------------------------------------------------------
    def start_run(self, project_id: str, message: str) -> str:
        # No await between the active-run check (route) and these inserts, so two POSTs cannot both pass.
        run_id = self.store.create_run(project_id)
        user_message = self.store.add_message(project_id, "user", message, run_id)
        self.emit(
            run_id,
            "run.started",
            {
                "user_message_id": user_message.id,
                "provider": self.settings.provider,
                "model": self.settings.model,
            },
        )
        self._cancel[run_id] = asyncio.Event()
        task = asyncio.create_task(self._supervise(run_id, project_id, message))
        self._tasks[run_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(run_id, None))
        return run_id

    async def wait(self, run_id: str) -> None:
        task = self._tasks.get(run_id)
        if task:
            await asyncio.wait({task})

    def request_cancel(self, run_id: str) -> bool:
        """True if cancellation was requested, False if the run had already finished."""
        run = self.store.get_run(run_id)
        if run is None or run.status != "running" or run_id not in self._cancel:
            return False
        self._cancel[run_id].set()
        return True

    async def _supervise(self, run_id: str, project_id: str, message: str) -> None:
        cancel = self._cancel[run_id]
        status, error = "failed", "the agent ended without finishing"
        try:
            if self.runner is None:
                error = "no agent runner is configured"
            else:
                ctx = RunContext(
                    run_id=run_id,
                    project_id=project_id,
                    user_message=message,
                    emit=lambda t, p: self.emit(run_id, t, p),
                    cancelled=cancel.is_set,
                    project=_Handle(self.store, project_id, run_id),
                )
                status, error = await self._run_runner(self.runner, ctx, cancel)
        except Exception as exc:
            logger.exception("run %s crashed", run_id)
            status, error = "failed", type(exc).__name__
        finally:
            self.ensure_finished(run_id, status, error)
            self._cancel.pop(run_id, None)

    async def _run_runner(
        self, runner: AgentRunner, ctx: RunContext, cancel: asyncio.Event
    ) -> tuple[str, str | None]:
        task = asyncio.ensure_future(runner(ctx))
        cancel_wait = asyncio.ensure_future(cancel.wait())
        try:
            await asyncio.wait({task, cancel_wait}, return_when=asyncio.FIRST_COMPLETED)
            if not task.done():
                await asyncio.wait({task}, timeout=self.cancel_grace_s)
                if not task.done():
                    task.cancel()
                    await asyncio.wait({task})
        finally:
            cancel_wait.cancel()
        if cancel.is_set():
            return "cancelled", None
        if task.cancelled():
            return "cancelled", None
        exc = task.exception()
        if exc is not None:
            return "failed", type(exc).__name__
        return "failed", "the agent ended without finishing"

    def ensure_finished(self, run_id: str, status: str, error: str | None) -> None:
        """Close open steps and append run.finished, only if the runner did not already finish the run."""
        run = self.store.get_run(run_id)
        if run is None or run.status != "running":
            return
        events = self.store.list_events(run_id)
        started = {e.payload.step_id: e for e in events if e.type == "step.started"}  # type: ignore[attr-defined]
        done = {e.payload.step_id for e in events if e.type == "step.finished"}  # type: ignore[attr-defined]
        for step_id, event in started.items():
            if step_id not in done:
                self.emit(
                    run_id,
                    "step.finished",
                    {
                        "step_id": step_id,
                        "status": "error",
                        "output": {},
                        "duration_ms": _elapsed_ms(event.ts),
                        "error": "closed by backend",
                    },
                )
        usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "iterations": 0,
            "tool_calls": len(started),
        }
        self.emit(
            run_id, "run.finished", {"status": status, "error": error, "usage": usage}
        )

    def recover_interrupted(self) -> None:
        for run_id in self.store.running_run_ids():
            self.ensure_finished(run_id, "failed", "interrupted by a server restart")


def _elapsed_ms(since: datetime) -> int:
    return max(0, int((datetime.now(since.tzinfo) - since).total_seconds() * 1000))
