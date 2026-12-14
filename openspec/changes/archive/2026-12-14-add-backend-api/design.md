## Context

Greenfield backend. Contract: `docs/design/event-contract.md`. Stack for this slice: FastAPI, Pydantic v2, stdlib `sqlite3`, uvicorn; no ORM, no SSE library, no broker. Everything runs in one asyncio event loop in one process (modular monolith, `final-plan.md` §22).

## Modules

- `src/domain/models.py`, `src/domain/events.py` — schemas; `EVENT_PAYLOADS: dict[str, type[BaseModel]]` maps type → payload model, `AgentEvent` validates `payload` against it (BACKEND-API-001).
- `src/store/sqlite.py` — `Store(path | ":memory:")`, synchronous API (below).
- `src/api/app.py` — `create_app(*, db_path, settings, runner=None, cancel_grace_s=5.0)`; `src/api/runs.py` — `RunManager` (broker + supervisor); `src/api/routes.py` — routers. `Settings(provider, model, api_key | None)` is a plain dataclass read from env by the composition root (`TIMBER_PROVIDER` default `scripted`, `TIMBER_MODEL`, `ANTHROPIC_API_KEY`) and injected in tests.

## SQLite schema

```
projects(id TEXT PK, name TEXT, created_at TEXT, next_part_seq INTEGER DEFAULT 1)
messages(id TEXT PK, project_id, role, text, run_id NULL, created_at, rowid order = insertion order)
revisions(id TEXT PK, project_id, number INTEGER, run_id NULL, summary, parts_json TEXT, created_at, UNIQUE(project_id, number))
runs(id TEXT PK, project_id, status TEXT, created_at)           -- status: running | completed | failed | cancelled | budget_exceeded
events(run_id, seq INTEGER, ts, type, payload_json, PRIMARY KEY(run_id, seq))
```

`append_event` runs in one transaction: validate → reject if the run already has `run.finished` → `seq = COALESCE(MAX(seq),0)+1` → insert → on `run.finished` also `UPDATE runs SET status`. The table is never updated or deleted from. Revision `number` is `MAX+1` per project inside a transaction; `allocate_part_id` increments `projects.next_part_seq` (so removal never frees an id). `parts_json` is a frozen snapshot.

Store interface (sync; lets the API group and the store group work in parallel):

```
create_project(name) -> Project            get_project(id) -> Project | None
add_message(project_id, role, text, run_id=None) -> Message      list_messages(project_id) -> list[Message]
list_runs(project_id) -> list[RunRow]       # oldest first: run_id, status, created_at
allocate_part_id(project_id) -> str
create_revision(project_id, run_id, summary, parts) -> Revision  current_revision(project_id) -> Revision | None
list_revisions(project_id) -> list[RevisionSummary]              get_revision(project_id, number) -> Revision | None
create_run(project_id) -> str              get_run(run_id) -> RunRow | None
active_run_id(project_id) -> str | None    running_run_ids() -> list[str]
append_event(run_id, type, payload) -> AgentEvent                list_events(run_id, after=0) -> list[AgentEvent]
```

## Runner seam

```
AgentRunner = Callable[[RunContext], Awaitable[None]]
RunContext: run_id, project_id, user_message: str, emit(type, payload) -> AgentEvent, cancelled() -> bool, project: ProjectHandle
ProjectHandle: current_revision(), allocate_part_id(), commit_revision(summary, parts) -> Revision   # thin wrappers over Store, bound to project_id/run_id
```

The runner is injected via `create_app(runner=...)`. `add-agent-loop` supplies the real one by binding provider, tools and budget (`functools.partial` around `run_agent`) in the composition root; tests supply stubs. With `runner=None` every run fails (BACKEND-API-008.S4).

## Event fan-out

`RunManager` keeps `subscribers: dict[run_id, set[asyncio.Queue]]`. `emit(type, payload)` (sync, called inside the loop thread) does: `store.append_event` → for each subscriber queue `put_nowait(event)`. Because persist happens first and everything runs on the single event-loop thread, a subscriber can never observe an unpersisted event (BACKEND-API-007.S2).

SSE handler (`async def`, `StreamingResponse`): 1) register a queue, 2) read `store.list_events(run_id, after)` (no `await` between 1 and 2, so nothing is missed), 3) yield the stored events, 4) drain the queue, skipping `seq <= last_sent` (dedupe, belt and braces), 5) stop after yielding `run.finished`, 6) always unregister in `finally`. If the run is already finished, step 3 already contains `run.finished` and the stream closes without waiting on the queue. Resume point: `after` query, else `Last-Event-ID`, else 0; `after` is `Query(ge=0)`.

All route handlers are `async def` so every sqlite call happens on the loop thread; the connection is created with `check_same_thread=False` (Starlette's `TestClient` builds the app in another thread). `shortcut: one shared connection, short sync queries on the loop, upgrade to a thread pool / aiosqlite when a query can take long (Postgres milestone)`.

## Run lifecycle and the single-active-run rule

`POST /runs`: validate → `store.active_run_id(project_id)` not None → 409 → `create_run` + `add_message(..., run_id=run_id)` (the user message carries the run id) → `asyncio.create_task(supervise(run))` → 202. The check-and-insert has no `await`, so two concurrent POSTs cannot both pass. `supervise` appends `run.started` (provider/model from `Settings`), awaits `runner(ctx)` in a `try/except Exception`, then in `finally` ensures termination **guarded by `store.get_run(run_id).status != "running"`**: only if no `run.finished` is stored, close open steps (tracked by the emit wrapper: `step.started` adds `step_id`, `step.finished` removes it) and append `run.finished(failed, error=<exception class name>)`. The runner owns the terminal event in the normal path (including its own cancelled finish); the backend never appends after a stored `run.finished`, and the exception message is never written to an event (no-secrets rule shared with `add-agent-loop`). Status is derived from the stored `run.finished`, so 409 lifts exactly when the run is finished. On startup, `running_run_ids()` are closed the same way ("interrupted by a server restart"). The `emit` wrapper also stores an assistant `Message` on `assistant.message`.

## Cancellation

`POST /runs/{id}/cancel`: unknown → 404; finished → 200 no-op; else set `cancel_flags[run_id]` and schedule a grace timer (`asyncio.wait_for(shield(task), cancel_grace_s)`); respond 202. `ctx.cancelled()` reads the flag. If the runner finishes in time it emits `run.finished(cancelled)` itself. On timeout the supervisor calls `task.cancel()` and awaits the task (the loop emits its own `step.finished(error)` + `run.finished(cancelled)` while handling `CancelledError`), then, only if no `run.finished` is stored, closes open steps and appends `run.finished(cancelled)` itself (BACKEND-API-011.S5). If the runner exits without `run.finished` after a cancel request the status is `cancelled`, not `failed`.

## Testing notes

Use Starlette `TestClient` for sync tests and `httpx.AsyncClient(transport=ASGITransport(app))` plus `@pytest.mark.anyio` for async ones (anyio's pytest plugin ships with starlette/httpx; no `pytest-asyncio`). Note that `ASGITransport` buffers a response until the app finishes — fine, because SSE streams here end at `run.finished`; gate stub runners with `asyncio.Event` to test live delivery and the 409/cancel paths deterministically. No test uses `sleep` for ordering.

## Decisions and risks

- The backend, not the agent, emits `run.started` so the "first event" invariant holds even if the runner crashes immediately. `add-agent-loop` MUST NOT emit it.
- Per-type payload validation at emit time catches agent/frontend schema drift early; cost: adding an event type means touching `EVENT_PAYLOADS`.
- Single process only: subscribers live in memory. Replay from the store keeps clients correct after a reconnect, but a second API process would not see live events (accepted for this slice).
- No auth, no CORS (the Vite dev server proxies `/api`).
