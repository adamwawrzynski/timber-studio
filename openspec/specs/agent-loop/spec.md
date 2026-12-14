# agent-loop Specification

## Purpose
TBD - created by archiving change add-agent-loop. Update Purpose after archive.
## Requirements
### Requirement: AGENT-LOOP-001 — Run lifecycle events
`run_agent` SHALL NOT emit `run.started` (the backend emits it before invoking the runner). `run_agent` SHALL emit
`run.finished` as its last event, exactly once per run, on every outcome (completed, failed, cancelled, budget_exceeded), and
SHALL emit no event after it. `run.finished.usage` SHALL report `input_tokens`, `output_tokens`, `iterations` (provider calls
made) and `tool_calls` (tool steps started) accumulated over the run.

#### Scenario: AGENT-LOOP-001.S1 — Text-only run completes
- **WHEN** the provider answers the first turn with text and no tool calls
- **THEN** the emitted types are `assistant.delta`+, `assistant.message`, `run.finished` in that order (no `run.started`), and `run.finished.status` is `completed` with `iterations` 1 and `tool_calls` 0

#### Scenario: AGENT-LOOP-001.S2 — Provider failure still yields one terminal event
- **WHEN** the provider raises an exception during the second turn
- **THEN** exactly one `run.finished` with status `failed` and `error` equal to the exception class name is emitted last, and `run_agent` returns normally instead of raising

### Requirement: AGENT-LOOP-002 — Tool step pairing
For every tool call the loop starts (a call that is never started because of a budget stop or cancellation emits no step events), the loop SHALL emit `step.started` (kind `tool`, tool name, tool input, `phase` null, a `step_id` unique
within the run) followed by exactly one `step.finished` with the same `step_id`, a `status` of `ok` or `error`, the tool output
and `duration_ms`. Tool results SHALL be returned to the provider as observations on the next turn, correlated by the provider's tool call id.

#### Scenario: AGENT-LOOP-002.S1 — Successful tool call is bracketed by started and finished
- **WHEN** the provider requests `get_project_summary` and the tool succeeds
- **THEN** `step.started` and `step.finished(status="ok")` with the same `step_id` are emitted consecutively, with `duration_ms` >= 0 and the tool result as `output`

#### Scenario: AGENT-LOOP-002.S2 — Observation reaches the next provider turn
- **WHEN** a tool call completes and the loop calls the provider again
- **THEN** the messages passed to the provider contain a tool result whose id equals the requested tool call id and whose content equals the step output

### Requirement: AGENT-LOOP-003 — Tool failures are observations
Unknown tool names, input that fails pydantic validation and exceptions raised by a tool SHALL NOT crash the run. Each SHALL
produce `step.started` then `step.finished(status="error")` with a non-empty `error`, SHALL be returned to the provider as an
error observation, and SHALL leave project state unchanged.

#### Scenario: AGENT-LOOP-003.S1 — Unknown tool
- **WHEN** the provider requests a tool name that is not registered
- **THEN** a paired error step is emitted, the next provider turn receives an error observation, and the run continues

#### Scenario: AGENT-LOOP-003.S2 — Invalid input
- **WHEN** the provider calls `add_part` with a negative size
- **THEN** a paired error step is emitted, no `revision.created` is emitted and the project state has no new part

#### Scenario: AGENT-LOOP-003.S3 — Tool raises
- **WHEN** a tool implementation raises an exception
- **THEN** a paired error step is emitted and the run still ends with a single `run.finished`

### Requirement: AGENT-LOOP-004 — Demo tools and project effects
The loop SHALL provide the tools `add_part`, `remove_part` and `get_project_summary`, which act only through the injected
`ProjectState` port. A successful mutating call SHALL create exactly one revision and the loop SHALL emit `revision.created`
(`revision_id`, `number`, `summary`, `step_id` of the causing step, `parts_changed`) after the corresponding `step.finished`.
Read-only calls and failed calls SHALL NOT create revisions or emit `revision.created`. Part ids are allocated by the port, not by the model.

#### Scenario: AGENT-LOOP-004.S1 — add_part creates a revision
- **WHEN** `add_part` succeeds with a valid box specification
- **THEN** the step output contains the allocated part id, exactly one `revision.created` follows with `parts_changed` equal to that id, and the port's current revision contains the part

#### Scenario: AGENT-LOOP-004.S2 — get_project_summary is read-only
- **WHEN** `get_project_summary` is called
- **THEN** it returns the part ids, names and sizes of the current revision and no `revision.created` is emitted

#### Scenario: AGENT-LOOP-004.S3 — remove_part of an unknown id
- **WHEN** `remove_part` is called with an id that is not in the current revision
- **THEN** the step finishes with `status="error"` and no revision is created

#### Scenario: AGENT-LOOP-004.S4 — Tools depend only on the port
- **WHEN** the demo tools run against a recording `ProjectState` test double
- **THEN** every state read and write goes through the port's methods and nothing else (no sqlite, no filesystem, no network)

### Requirement: AGENT-LOOP-005 — Assistant message emission
For every provider turn with non-empty text the loop SHALL emit zero or more `assistant.delta` events with a stable
`message_id`, in order, followed by one `assistant.message` with the same `message_id` whose `text` equals the concatenation
of the deltas. Turns with empty text SHALL emit no assistant events.

#### Scenario: AGENT-LOOP-005.S1 — Deltas concatenate to the final message
- **WHEN** a turn streams its text through several chunks
- **THEN** the `assistant.delta` texts joined in order equal `assistant.message.text` and all share one `message_id`

### Requirement: AGENT-LOOP-006 — Budgets
The loop SHALL enforce `max_iterations` (default 8) and `max_tool_calls` (default 20). It SHALL NOT call the provider more than
`max_iterations` times and SHALL NOT start more than `max_tool_calls` tool steps. When either limit would be exceeded the run
SHALL end with `run.finished.status = "budget_exceeded"` and no further provider or tool calls.

#### Scenario: AGENT-LOOP-006.S1 — Iteration limit
- **WHEN** the provider requests a tool on every turn and `max_iterations` is 3
- **THEN** the provider is called exactly 3 times and the run ends `budget_exceeded` with `usage.iterations` 3

#### Scenario: AGENT-LOOP-006.S2 — Tool-call limit
- **WHEN** one turn requests more tool calls than `max_tool_calls` allows
- **THEN** exactly `max_tool_calls` tool steps are started and paired, the rest are not started, and the run ends `budget_exceeded`

### Requirement: AGENT-LOOP-007 — Cancellation
The loop SHALL evaluate the injected `cancelled()` callable before each provider call and before each tool call. When it
returns true the loop SHALL start no further steps and SHALL end with `run.finished.status = "cancelled"`. If the run task is
cancelled by `asyncio` while a tool step is open, the loop SHALL emit `step.finished(status="error", error="cancelled")` for that
step, then `run.finished(cancelled)`, then re-raise `asyncio.CancelledError`.

#### Scenario: AGENT-LOOP-007.S1 — Cancel between tool calls
- **WHEN** `cancelled()` becomes true after the first of two requested tool calls completes
- **THEN** the second tool call is not started, every started step is finished, and the run ends `cancelled`

#### Scenario: AGENT-LOOP-007.S2 — Task cancelled mid-tool
- **WHEN** the asyncio task running the loop is cancelled while a tool is executing
- **THEN** the open step is closed with an error step finish, `run.finished(cancelled)` is emitted, and `CancelledError` propagates

### Requirement: AGENT-LOOP-008 — Scripted provider
`ScriptedProvider` SHALL return a fixed sequence of turns without network or API key, with deterministic tool call ids
(`call_1`, `call_2`, …) and text chunking, so that the same script yields the same normalized event sequence on every run. The
package SHALL include a `plant_stand` script that, for a plant-stand request, calls `add_part` at least four times and then
answers with a summary. When the script is exhausted `ScriptedProvider` SHALL return a final text-only turn instead of raising.

#### Scenario: AGENT-LOOP-008.S1 — Plant-stand scenario
- **WHEN** `run_agent` runs with `ScriptedProvider.plant_stand()` and the in-memory port
- **THEN** at least four `revision.created` events are emitted in increasing `number` order, the last `assistant.message` mentions the number of parts, and `run.finished.status` is `completed`

#### Scenario: AGENT-LOOP-008.S2 — Deterministic replay
- **WHEN** the same script is run twice against fresh ports
- **THEN** the event type and payload sequences are identical after removing timestamps and `duration_ms`

### Requirement: AGENT-LOOP-009 — Anthropic provider adapter
`AnthropicProvider` SHALL translate neutral messages and tool specs into the Anthropic Messages API format, map `tool_use`
blocks to tool calls and `text` blocks to turn text, return tool results as `tool_result` blocks, and report `usage` input and
output tokens. It SHALL import the `anthropic` package lazily and SHALL fail at construction, before any network call, with a
`ProviderUnavailable` error when the package or the API key is missing, without including the key in the error. Construction
happens at run time inside the runner (AGENT-LOOP-011/012), never at app startup, so a missing key fails the run, not the app.

#### Scenario: AGENT-LOOP-009.S1 — Response mapping with a stub client
- **WHEN** a stub client returns a response with a text block, a `tool_use` block and usage counts
- **THEN** `complete` returns a turn with that text, one tool call carrying the block id, name and input, and the same token usage, and the request sent to the stub contains the tool specs and the previous `tool_result`

#### Scenario: AGENT-LOOP-009.S2 — Missing key or package fails early
- **WHEN** `AnthropicProvider` is constructed without an API key
- **THEN** it raises a provider-unavailable error whose message does not contain any key material, and no client call is made

### Requirement: AGENT-LOOP-010 — No secrets in events
Events, tool outputs and error strings emitted by the loop SHALL NOT contain provider configuration or credentials. A provider
failure SHALL be reported in `run.finished.error` as the exception class name only, never the exception message.

#### Scenario: AGENT-LOOP-010.S1 — Provider error message is not leaked
- **WHEN** the provider raises an exception whose message contains the string `sk-secret-key`
- **THEN** no emitted event payload contains `sk-secret-key` and `run.finished.error` equals the exception class name

### Requirement: AGENT-LOOP-011 — Default composition
`src/app.py` SHALL expose `create_default_app()` returning `create_app(...)` (from `add-backend-api`) configured from the
environment: `TIMBER_PROVIDER` (`scripted` by default, or `anthropic`), `TIMBER_MODEL`, `TIMBER_DB` (default `data/timber.db`),
`ANTHROPIC_API_KEY`, with the runner built by `make_runner` from a provider factory for the selected provider. The provider is
constructed lazily inside the runner at run time, not at app startup; a `ProviderUnavailable` error raised then (for example a
missing key) SHALL be caught by the runner and end the run with `run.finished(failed, error="ProviderUnavailable")`. The app SHALL
start without any API key; with provider `anthropic` and no key, `/api/config` SHALL report `has_key=false`, and no key material or
exception message SHALL appear in events or responses. The module SHALL be launchable with
`uvicorn src.app:create_default_app --factory`.

#### Scenario: AGENT-LOOP-011.S1 — Scripted default app runs end to end over HTTP
- **WHEN** a client creates a project on `create_default_app()` (scripted provider, temporary database), posts a message to `/api/projects/{id}/runs`, and reads the finished run's events
- **THEN** the events start with the backend's `run.started`, contain paired `step.started`/`step.finished`, at least one `revision.created`, an `assistant.message`, and end with `run.finished` status `completed`, and `GET /api/projects/{id}` returns a `current_revision` containing the created parts

#### Scenario: AGENT-LOOP-011.S2 — Anthropic provider without a key fails cleanly
- **WHEN** the app is created with provider `anthropic` and no `ANTHROPIC_API_KEY`, and a run is started
- **THEN** the app started normally, `/api/config` returned `has_key=false`, and the run ends with `run.finished(failed)` whose `error` is `ProviderUnavailable` and whose payload and all stored events contain no key material and no exception message

### Requirement: AGENT-LOOP-012 — Runner adapter and handle-backed project state
`src/agent/state.py` SHALL provide `HandleProjectState`, an implementation of the agent's `ProjectState` port over a structural
`ProjectHandle` protocol (`current_revision()`, `allocate_part_id()`, `commit_revision(summary, parts)`) that SHALL NOT import
from `src/api`. Every successful mutation SHALL allocate ids only through the handle and commit exactly one revision; a failed
mutation SHALL commit nothing. `make_runner(provider_factory, tools, budget)`, where `provider_factory` is a zero-argument callable returning an `LLMProvider`, SHALL return a callable accepting the backend's
`RunContext` (`run_id`, `project_id`, `user_message`, `emit`, `cancelled`, `project`) that, at run time, calls the factory, builds a `HandleProjectState` from
`ctx.project` and awaits `run_agent` with the context's `emit` and `cancelled`. If the factory raises `ProviderUnavailable` the runner SHALL emit
`run.finished(failed, error="ProviderUnavailable")` through `ctx.emit` and return normally.

#### Scenario: AGENT-LOOP-012.S1 — add_part commits one revision through the handle
- **WHEN** `HandleProjectState.add_part` is called against a recording handle whose current revision has one part
- **THEN** the handle's `allocate_part_id` is called once, `commit_revision` is called once with the existing part plus the new part, and the returned `Revision` is the one the handle returned

#### Scenario: AGENT-LOOP-012.S2 — remove_part of an unknown id commits nothing
- **WHEN** `HandleProjectState.remove_part` is called with an id absent from the handle's current revision
- **THEN** `PartNotFound` is raised and `commit_revision` is never called

#### Scenario: AGENT-LOOP-012.S3 — make_runner drives run_agent through the context
- **WHEN** the runner returned by `make_runner` (factory returning a `ScriptedProvider`) is awaited with a stub context (recording `emit`, `cancelled` false, fake handle)
- **THEN** all events reach `ctx.emit`, none is `run.started`, the last is `run.finished`, and `ctx.project.commit_revision` was used for every revision

#### Scenario: AGENT-LOOP-012.S4 — Unavailable provider fails the run, not the runner
- **WHEN** the runner is awaited with a provider factory that raises `ProviderUnavailable("missing sk-secret-key")`
- **THEN** exactly one event is emitted, `run.finished` with `status="failed"` and `error="ProviderUnavailable"`, it contains no `sk-secret-key`, and the runner returns without raising
