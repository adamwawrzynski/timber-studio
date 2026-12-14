## Why

The web app has to be tested against something that behaves like the real agent: streams text, calls tools, changes the
project, fails, gets cancelled, runs out of budget. Without a basic agent loop there is nothing to prove that the backend
captures the agent's answers and effects and that the UI renders them correctly. This slice builds the smallest loop that
produces the complete, ordered event stream described in `docs/design/event-contract.md`, with no skills, no CAD and no
LangGraph, and with a deterministic scripted provider so the whole chain can be tested without an API key.

## What Changes

- New package `src/agent/`: `run_agent(...)` loop (provider → tool calls → observation → repeat) that reports everything
  through an injected `emit(event_type, payload)` and never touches HTTP or sqlite.
- `LLMProvider` protocol with two implementations: `ScriptedProvider` (deterministic, no key, includes a multi-step
  plant-stand scenario) and `AnthropicProvider` (optional extra, lazy import, tested only with a stub client).
- Tool registry with pydantic-validated inputs and three demo tools: `add_part`, `remove_part`, `get_project_summary`,
  operating through an injected `ProjectState` port (in-memory implementation for tests; the backend supplies the sqlite one).
- Runner seam: `HandleProjectState` (ProjectState port over the backend's `ProjectHandle`, structural typing) and
  `make_runner(provider_factory, tools, budget)` (provider built lazily at run time) producing the backend's `AgentRunner`; plus `src/app.py::create_default_app()`,
  the env-configured composition root (scripted by default; no key needed to start).
- Deterministic harness rules: iteration and tool-call budgets, cancellation checks, tool failures returned to the model as
  observations, exactly one terminal `run.finished`, no secrets in events.

Non-goals: skills, LangGraph and checkpointing, CadQuery/GLB, sandboxed code execution, verification gate, multi-turn history
across runs, provider token streaming for Anthropic, BYOK handling (key comes from the environment).

## Capabilities

### New Capabilities
- `agent-loop`: the agent run loop, provider protocol and adapters, tool registry with demo tools, budgets, cancellation and
  event emission.

### Modified Capabilities
<!-- none: no canonical specs exist yet -->

## Impact

- New code under `src/agent/` and `src/app.py`, tests under `tests/agent/`. Optional dependency extra `anthropic` in `pyproject.toml`;
  `pydantic` becomes a runtime dependency (shared with `add-backend-api`).
- Consumes `src/domain/` (`AgentEvent` types, `Part`, `Revision`) owned by `add-backend-api`; the backend emits `run.started`,
  provides `RunContext` (`emit`, `cancelled`, `ProjectHandle`) and persists revisions; this change wires the provider choice.
- Adds the `requirement` pytest marker usage for the OpenSpec coverage check.
