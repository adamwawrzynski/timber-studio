# Shared contract: backend ⇄ agent loop ⇄ web app (vertical slice 1)

Single source of truth for the three OpenSpec changes `add-backend-api`, `add-agent-loop`, `add-web-frontend`.
`add-backend-api` owns the schemas and HTTP surface; the other two consume them. Change this file and all three
specs together. Scope: prove that the agent's answers and effects are captured and shown in the web app. No skills,
no CadQuery/GLB, no auth, no BYOK UI, no LangGraph (see "Decisions").

## Decisions (made for this slice; revisit at the spec checkpoint)

- Backend: FastAPI + Pydantic v2 + stdlib `sqlite3`; SSE via `StreamingResponse` (no extra SSE dependency); `uvicorn`; `httpx` for tests.
- Agent loop: a small hand-written async loop (provider → tool calls → observe → repeat) with deterministic budgets. LangGraph is deferred to the checkpointing milestone; the loop sits behind `run_agent(...)` so it can be swapped.
- LLM providers: `ScriptedProvider` (deterministic, no key, used by tests and the "demo" mode) and `AnthropicProvider` (optional extra `anthropic`, key from `ANTHROPIC_API_KEY`, lazy import).
- Demo tools (effects visible in the app): `add_part`, `remove_part`, `get_project_summary`. Geometry is a box primitive rendered by Three.js directly from the parts JSON (no CAD, no GLB yet).
- Sandbox tooling: use `command uv` / `command pnpm` (the shell wrappers fail), set `UV_CACHE_DIR=$TMPDIR/uvcache`; system `python3` is 3.9, so run repo scripts with `uv run python`.
- Layout: `src/domain/` (schemas), `src/store/` (sqlite), `src/agent/`, `src/api/`; frontend in `web/` (Vite + React + TypeScript + React Three Fiber + Vitest); Vite dev server proxies `/api` to `http://127.0.0.1:8000`.

## Domain schemas (`src/domain/`)

```
Part      { id: "P-001", name: str, kind: "box", size_mm: [x,y,z], position_mm: [x,y,z],
            rotation_deg: [x,y,z] = [0,0,0], material: str, color: "#rrggbb" }   # y is up; position is the box centre
Revision  { id: str, number: int (1-based per project), run_id: str|null, summary: str, parts: [Part], created_at }
Project   { id: str, name: str, created_at }
Message   { id: str, project_id, role: "user"|"assistant", text: str, run_id: str|null, created_at }
```

Part ids are allocated by the backend (`P-001`, `P-002`, …, never reused within a project). Every part-mutating tool call that
changes state creates exactly one new Revision; read-only calls create none.

## Event envelope (`src/domain/events.py`)

```
AgentEvent { seq: int (1-based, gap-free per run), run_id: str, project_id: str, ts: ISO-8601 UTC,
             type: str, payload: object }
```

| type | payload |
|---|---|
| `run.started` | `{ user_message_id, provider: "scripted"\|"anthropic", model: str }` |
| `assistant.delta` | `{ message_id, text }` (text chunk, append in order) |
| `assistant.message` | `{ message_id, text }` (final full text; replaces deltas) |
| `step.started` | `{ step_id, kind: "tool"\|"skill"\|"code"\|"check"\|"plan"\|"ask", name, phase: str\|null, input: object }` |
| `step.finished` | `{ step_id, status: "ok"\|"error", output: object, duration_ms: int, error: str\|null }` |
| `revision.created` | `{ revision_id, number, summary, step_id, parts_changed: [part_id] }` |
| `run.finished` | `{ status: "completed"\|"failed"\|"cancelled"\|"budget_exceeded", error: str\|null, usage: { input_tokens, output_tokens, iterations, tool_calls } }` |

Rules: `run.started` is emitted by the backend (before it calls the agent runner; provider/model come from backend settings) and is first, `run.finished` is last and exactly once. Every `step.started` is followed by a `step.finished`
with the same `step_id` (also on error and on cancel). The slice only emits `kind: "tool"`; the other kinds are reserved for the
UI icon set. `phase` is a free string; this slice's loop uses `null` and the UI shows a single "Work" group.

## HTTP API (prefix `/api`)

| Method + path | Behaviour |
|---|---|
| `GET /health` | `{ "status": "ok" }` |
| `GET /config` | `{ "provider": "scripted"\|"anthropic", "has_key": bool }` — `has_key` is true for `scripted`, and false when provider is anthropic and no key is configured |
| `POST /projects` `{name}` | 201 `Project` |
| `GET /projects/{id}` | `{ project, current_revision: Revision\|null }`; 404 `{detail}` if unknown |
| `GET /projects/{id}/messages` | `[Message]` oldest first |
| `GET /projects/{id}/runs` | `[{ run_id, status, created_at }]` oldest first (includes runs that never produced an assistant message); 404 unknown project |
| `GET /projects/{id}/revisions` | `[Revision]` without `parts`, plus `parts_count`; `GET /projects/{id}/revisions/{number}` returns the full `Revision` |
| `POST /projects/{id}/runs` `{message}` | 202 `{ run_id }`; stores the user Message (its `run_id` is the new run's id), starts the run in the background; 404 unknown project; 422 empty message; 409 if a run is already active for the project |
| `GET /runs/{run_id}` | `{ run_id, project_id, status: "running"\|"completed"\|"failed"\|"cancelled"\|"budget_exceeded", events: [AgentEvent] }` — `events` is the full ordered array |
| `GET /runs/{run_id}/events?after=<seq>` | `text/event-stream`. Each stored event with `seq > after` (also honours `Last-Event-ID`) is sent first, then live events; one SSE message per event: `id: <seq>`, `event: agent_event`, `data: <AgentEvent JSON>`. Stream ends after `run.finished`. Late subscribers to a finished run get the full replay then the stream closes. |
| `POST /runs/{run_id}/cancel` | 202; the run ends with `run.finished.status = "cancelled"`; 404 unknown; no-op 200 if already finished |

Events are persisted in an append-only table before being published; replay from the store is the only source of truth
(no re-running the agent).

## Agent loop contract (`src/agent/`)

```
run_agent(*, run_id, project_id, user_message, provider, tools, project, emit, budget, cancelled) -> RunResult
make_runner(provider_factory, tools, budget) -> AgentRunner      # AgentRunner = Callable[[RunContext], Awaitable[None]]
```
- Terminal ownership: the runner owns `run.finished` in the normal path, including when its task is cancelled by the backend.
  The backend appends `run.finished` and closes open steps ONLY IF no `run.finished` is stored yet (never appends after one).
  If the runner raises, the backend writes `run.finished(failed, error=<exception class name>)`; the message text is never stored.
- The backend owns `RunContext{run_id, project_id, user_message, emit, cancelled(), project: ProjectHandle}` and
  `ProjectHandle{current_revision(), allocate_part_id(), commit_revision(summary, parts) -> Revision}`. `make_runner` wraps
  `ctx.project` in `HandleProjectState` (a `ProjectState` port implementation, structural typing, no import from `src/api`) and
  calls `run_agent` with `ctx.emit` / `ctx.cancelled`.
- `emit(event_type, payload)` is injected by the backend; the loop never touches HTTP or sqlite. The loop does NOT emit
  `run.started` (the backend does); it emits everything after it, ending with exactly one `run.finished`. If the runner exits
  without `run.finished`, the backend closes open steps and appends `run.finished(failed)` (or `cancelled` after a cancel) — guarded as above.
- `provider.complete(messages, tool_specs, on_text=None) -> AssistantTurn { text: str, tool_calls: [{id, name, input}], usage }`;
  `on_text(chunk)` feeds `assistant.delta`.
- The loop owns ids: `step-<n>` for steps, `msg-<n>` for assistant messages, deterministic per run. The `ProjectState` port
  allocates part ids and revision numbers.
- One `assistant.message` per model turn with non-empty text; the backend stores one assistant `Message` per `assistant.message`.
- Budget: `max_iterations` (default 8), `max_tool_calls` (default 20); exceeding ends the run with `budget_exceeded`. Tool errors
  become `step.finished(status="error")` and are fed back to the model; unknown tool name and invalid input are tool errors, not crashes.
- Tool call: `step.started` → execute → `step.finished`; a successful mutation additionally emits `revision.created`.
- Cancellation is checked between iterations and before each tool call.
- Chat history of earlier runs is not replayed to the model in this slice; follow-up messages see the project through `get_project_summary`.
- Secrets (API keys) never appear in events, messages or logs; a provider failure is reported as the exception class name only.
- The provider is constructed lazily inside the runner at run time, not at app startup. `ProviderUnavailable` (e.g. no
  `ANTHROPIC_API_KEY`) is caught by the runner and ends the run with `run.finished(failed, error="ProviderUnavailable")`; the app
  itself always starts.
- Default composition: `src/app.py::create_default_app()` reads `TIMBER_PROVIDER` (default `scripted`), `TIMBER_MODEL`, `TIMBER_DB`
  (default `data/timber.db`), `ANTHROPIC_API_KEY`; run with `uv run uvicorn src.app:create_default_app --factory`.

## Web app contract (`web/`)

Implements `docs/design/v2-ui-reference.md` screens 17 (main view), 18 (step detail drawer) and 28 (in-chat states) only,
with tokens from `design-system/MASTER.md`. Chat 440 px on the left, live 3D viewport (rest), 56 px top bar. A "Run #N" card
renders `step.*` events as log lines (`name` + short result + duration; failures stay expanded; status = icon + label, never colour
alone); clicking a line opens the drawer (input, output, error, raw event JSON). Chat transcript: user text comes from stored user Messages; assistant text comes ONLY from run events
(`assistant.delta`/`assistant.message` folded by the reducer), never from stored assistant Messages (those stay in the API for
history only). Each user message with a `run_id` is followed by that run's card. "Run #N" is the 1-based index in
`GET /projects/{id}/runs`. On load the app fetches messages, the runs list and `GET /runs/{id}` per run, and resumes streaming
for any run that is still `running`. The user message is appended to the chat when `POST /runs` returns 202; on 409/404/422/network
error nothing is appended and the error is shown. Viewport renders the current revision's parts as
boxes and updates on `revision.created`. Selecting a part prefixes the message text with `@P-001 ` (no separate request field in this slice). Sending a message while connected uses `POST /runs` then `EventSource`/fetch-SSE with
resume from the last `seq`. In-chat states: no key (`/config.has_key=false`; scripted always reports `true`), lost connection (stream dropped before `run.finished`;
"Retry now" re-subscribes with `after=<last seq>`, "Stay offline" dismisses), budget reached (`run.finished.status=budget_exceeded`). All strings via i18n (EN).
Not in this slice: Assembly/Analysis tabs, Trace, History/Compare, References, Requirements, Replay, Parts list panel, auth.
