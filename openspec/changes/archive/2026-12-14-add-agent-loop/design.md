## Context

`docs/design/event-contract.md` fixes the event envelope, the HTTP surface (owned by `add-backend-api`) and the loop
contract. This change implements only the loop side: everything under `src/agent/`, with no knowledge of HTTP or sqlite.
Event `seq`, persistence and fan-out are the backend's job; the loop guarantees content and relative order.

## Goals / Non-Goals

- Goals: a complete, ordered, secret-free event stream for text, tool steps, revisions and terminal status; testable with no
  network and no key; harness limits enforced outside the model.
- Non-Goals: skills, LangGraph/checkpointing, history from earlier runs, Anthropic token streaming, real CAD.

## Decisions

**Hand-rolled async loop, LangGraph later.** The loop is ~100 lines: `while True: check cancel/budget → provider.complete →
emit text → for each tool call: check cancel/budget → execute → emit`. LangGraph earns its place when checkpoints and time
travel (M3/M4) need graph state; adding it now only adds a dependency and a second event model. `run_agent` stays the single
entry point so a LangGraph implementation can replace the body without touching the backend.

**Signature:**
`async run_agent(*, run_id, project_id, user_message, provider, tools, project, emit, budget, cancelled) -> RunResult`.
The backend emits `run.started` (provider/model come from its `Settings`) before calling the runner, so the loop emits
everything after it, up to and including exactly one `run.finished`.
`emit(type: str, payload: dict) -> None` (sync or awaitable result is awaited if needed); `cancelled() -> bool`;
`budget = Budget(max_iterations=8, max_tool_calls=20)`; `RunResult(status, error, usage)` mirrors `run.finished`.
`run_id`/`project_id` are passed through to tools/port; the envelope fields are added by the backend's `emit`.

**Provider protocol** (`src/agent/providers/base.py`):
`async complete(messages: list[ChatMessage], tools: list[ToolSpec], on_text: Callable[[str], None] | None = None) -> AssistantTurn`,
`ChatMessage` is a small neutral dataclass (`role`, `text`,
`tool_calls`, `tool_results`); `AssistantTurn(text, tool_calls: list[ToolCall(id, name, input)], usage: Usage(input_tokens, output_tokens))`.
Providers call `on_text(chunk)` for text as it becomes available; the loop forwards each chunk as `assistant.delta` and emits
`assistant.message` with the full text when the turn ends. The loop owns `message_id` (`msg-<n>`) and `step_id` (`step-<n>`),
deterministic per run.

**Tools** (`src/agent/tools.py`): `Tool(name, description, input_model: type[BaseModel], run: Callable[[BaseModel, ToolContext], dict])`.
Registry is a dict; `ToolSpec` (name, description, JSON schema from `input_model.model_json_schema()`) is derived from it, so
validation and the schema the model sees can never diverge. The loop validates with `input_model.model_validate(input)`; a
`ValidationError`, unknown name or any exception from `run` becomes `step.finished(status="error")` and an error observation
(`{"error": "<message>"}`); project state is only touched inside successful tool bodies, and mutations through the port are
atomic (a port call either creates a revision or raises). Tool error text is our own or pydantic's, not provider config.

**ProjectState port** (`src/agent/ports.py`, `typing.Protocol`): `current_parts() -> list[Part]`,
`add_part(spec: NewPart, *, run_id, summary) -> tuple[Part, Revision]`, `remove_part(part_id, *, run_id, summary) -> Revision`
(raises `KeyError`-like `PartNotFound`). The port allocates ids (`P-001`…) and revision numbers. `InMemoryProjectState` (in
`src/agent/testing.py`) implements it for tests; the backend implements it on sqlite. `Part`/`Revision` come from
`src/domain/` (owned by `add-backend-api`).

**Runner seam** (`src/agent/state.py`, `src/agent/runner.py`). The backend (`add-backend-api`) defines
`AgentRunner = Callable[[RunContext], Awaitable[None]]` with `RunContext{run_id, project_id, user_message, emit, cancelled(),
project: ProjectHandle}` and `ProjectHandle{current_revision(), allocate_part_id(), commit_revision(summary, parts) -> Revision}`.
This change mirrors `ProjectHandle` as a structural `typing.Protocol` in `src/agent/state.py` (no import from `src/api`).
`HandleProjectState(handle)` implements the agent's `ProjectState` port on it: `current_parts()` reads
`handle.current_revision().parts` (empty when `None`); `add_part` allocates the id through the handle, builds the new parts list
and commits one revision; `remove_part` raises `PartNotFound` before committing when the id is absent. `make_runner(provider_factory,
tools, budget)` returns `async def runner(ctx)` that calls the zero-argument `provider_factory()` at run time (catching `ProviderUnavailable` → emits `run.finished(failed, error="ProviderUnavailable")` and returns), wraps `ctx.project` in `HandleProjectState` and awaits `run_agent(...)`
with `ctx.emit` / `ctx.cancelled`; `InMemoryProjectState` remains for loop-only tests.

**Default composition** (`src/app.py`). `create_default_app()` reads `TIMBER_PROVIDER` (default `scripted`), `TIMBER_MODEL`,
`TIMBER_DB` (default `data/timber.db`) and `ANTHROPIC_API_KEY`, picks a provider **factory** (`ScriptedProvider.plant_stand` or a closure building
`AnthropicProvider` from the key), and returns `create_app(settings, runner=make_runner(factory, DEMO_TOOLS, Budget()))`. `AnthropicProvider`
construction fails without a key (`ProviderUnavailable`); because the factory is only called inside the runner at run time, the
app starts, `/config.has_key` is false, and the run ends `run.finished(failed, error="ProviderUnavailable")` emitted by the runner
(the backend's guarded fallback, which also records only the class name, covers any escaped exception). Run it with
`command uv run uvicorn src.app:create_default_app --factory`.

**Budgets and cancellation.** Before every provider call: `cancelled()` → `cancelled`; `iterations == max_iterations` →
`budget_exceeded`. Before every tool call: `cancelled()` → `cancelled`; `tool_calls == max_tool_calls` → `budget_exceeded`.
A turn that exhausts the last iteration with tool calls still executes them, then the next loop pass ends `budget_exceeded`
(the model never gets to see the result, which is acceptable for a safety stop). `asyncio.CancelledError` inside a tool is
caught, the open step closed with `error="cancelled"`, `run.finished(cancelled)` emitted, and the error re-raised.

**Terminal event.** The whole body runs in one `try/finally`-style wrapper: any provider exception ends as
`run.finished(failed, error=<ExceptionClassName>)`. Only the class name is reported, which also satisfies the no-secrets rule.
`emit` is called for `run.finished` exactly once via a single `finish(status, error)` function that no-ops on a second call.

**ScriptedProvider** (`src/agent/providers/scripted.py`): `ScriptedProvider(turns)` where a turn is `AssistantTurn`-like with
optional text and tool calls; ids `call_<n>`; text split on spaces into chunks for `on_text`; usage is a fixed small number per
turn; exhausted script returns "Done." text-only. `ScriptedProvider.plant_stand()` builds the multi-step demo: narrate, add
base, two uprights, three shelves (≥ 4 `add_part` calls), one deliberately invalid call is NOT included (error paths have their own tests), final summary
with the part count read from the last tool result.

**AnthropicProvider** (`src/agent/providers/anthropic.py`, extra `anthropic`): constructor takes `api_key` (default
`os.environ["ANTHROPIC_API_KEY"]`), `model`, and an optional injected `client` (tests pass a stub; with a stub no key or
package is needed). Without a client it imports `anthropic` lazily and raises `ProviderUnavailable("...")` for a missing
package or key. Mapping: tool specs → `{name, description, input_schema}`; assistant turn → content blocks; tool results →
`tool_result` blocks (`tool_use_id`, `content` JSON string, `is_error`) in a user message; response `text` blocks joined,
`tool_use` blocks → `ToolCall(id, name, input)`; `usage.input_tokens/output_tokens`. Non-streaming: it calls `on_text` once
with the whole text (shortcut: one delta per turn; upgrade to the SDK stream when latency matters).

**System prompt:** one short constant in `src/agent/prompts.py` telling the model it designs wooden furniture from boxes in mm
(y up) via the three tools and must answer briefly when done. Not tested beyond being passed to the provider.

## Risks / Trade-offs

- No history from earlier runs: a follow-up message only sees the project through `get_project_summary`. Acceptable for this
  slice; a `history` argument can be added without breaking callers.
- Final-iteration budget stop discards the last observations. Safe, simple, documented.
- Contract extension (`on_text`) and the runner seam are mirrored in `docs/design/event-contract.md`.

## Open Questions

- None. The backend stores one assistant `Message` per `assistant.message` event; the loop emits one per text-bearing turn.
