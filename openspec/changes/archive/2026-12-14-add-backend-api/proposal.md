## Why

Timber Studio has no backend yet. To prove that the agent's answers and effects are captured and shown in the web app (vertical slice 1, `final-plan.md` §25 M1) we need an HTTP/SSE surface, a persisted project state (parts and revisions) and an append-only event store that the web app can replay. The shared contract for the slice lives in `docs/design/event-contract.md`; this change owns the schemas and the HTTP surface, while `add-agent-loop` and `add-web-frontend` consume them.

## What Changes

- Add domain schemas in `src/domain/`: `Part`, `Revision`, `Project`, `Message`, and the `AgentEvent` envelope with one typed payload per event type.
- Add a SQLite store in `src/store/` (stdlib `sqlite3`): projects, messages, revisions (immutable snapshots, per-project numbering, never-reused part ids), runs, and an append-only event log with gap-free per-run `seq`.
- Add a FastAPI app factory `create_app(...)` in `src/api/` exposing the `/api` endpoints from the contract: health, config, projects, messages, runs list, revisions, start run, run status, SSE event stream (replay + live + `Last-Event-ID`), cancel.
- Add the run-launching seam: the backend starts a run as a background task, emits `run.started` itself, calls an injected agent runner with an `emit` callback that persists then publishes each event, and guarantees `run.finished` exactly once and closed steps even when the runner fails, returns early, or is cancelled. The runner owns the terminal event in the normal path; the backend appends it only if none is stored, and records only the exception class name (never the message).
- Enforce one active run per project (409) and mark runs left `running` by a crashed server as failed on startup.
- Tooling: add runtime deps `fastapi`, `uvicorn`, `pydantic`; dev dep `httpx`; register the `requirement` pytest marker.

Out of scope: the agent loop, providers and tools (`add-agent-loop`), the web app (`add-web-frontend`), auth, BYOK headers, Postgres, artifact storage, multi-process fan-out.

## Capabilities

### New Capabilities
- `backend-api`: project/message/revision persistence, the agent event schema and append-only event store, and the REST + SSE API used by the web app to start, observe, replay and cancel agent runs.

### Modified Capabilities
<!-- none: no canonical specs exist yet -->

## Impact

- New code: `src/domain/`, `src/store/`, `src/api/`; new tests under `tests/`.
- `pyproject.toml` / `uv.lock`: new dependencies and the `requirement` marker.
- `add-agent-loop` binds its loop to the `AgentRunner` seam defined here; `add-web-frontend` talks to the endpoints and event types defined here.
- No ADR: this is a new capability, so no earlier architectural decision is superseded.
