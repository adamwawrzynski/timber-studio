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
For every tool call the loop starts (a call that is never started because of a budget stop or cancellation emits no step events), the loop SHALL emit `step.started` (kind `tool`, tool name, tool input, `phase` per AGENT-LOOP-100, `decision_id` per AGENT-LOOP-101, a `step_id` unique
within the run) followed by exactly one `step.finished` with the same `step_id`, a `status` of `ok` or `error`, the tool output,
`duration_ms` and `revision_id` (AGENT-LOOP-102). Tool results SHALL be returned to the provider as observations on the next turn, correlated by the provider's tool call id.

#### Scenario: AGENT-LOOP-002.S1 — Successful tool call is bracketed by started and finished
- **WHEN** the provider requests `get_project_summary` and the tool succeeds
- **THEN** `step.started` and `step.finished(status="ok")` with the same `step_id` are emitted consecutively, with `duration_ms` >= 0 and the tool result as `output`; the `phase` is one of the AGENT-LOOP-100 phases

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
The loop SHALL enforce `max_iterations` (default 8) and `max_tool_calls` (default 40). It SHALL NOT call the provider more than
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
environment: `TIMBER_PROVIDER` (`anthropic`, `openai` or the offline demo `scripted`, chosen as AGENT-LOOP-060 describes), `TIMBER_MODEL`, `TIMBER_DB` (default `data/timber.db`),
`ANTHROPIC_API_KEY`, with the runner built by `make_runner` from a provider factory for the selected provider. The provider is
constructed lazily inside the runner at run time, not at app startup; a `ProviderUnavailable` error raised then (for example a
missing key) SHALL be caught by the runner and end the run with `run.finished(failed, error="ProviderUnavailable")`. The app SHALL
start without any API key; with provider `anthropic` and no key, `/api/config` SHALL report `has_key=false`, and no key material or
exception message SHALL appear in events or responses. The module SHALL be launchable with
`uvicorn src.app:create_default_app --factory`.

#### Scenario: AGENT-LOOP-011.S1 — Explicit scripted app runs end to end over HTTP
- **WHEN** a client creates a project on `create_default_app()` with `TIMBER_PROVIDER=scripted` (temporary database), posts a message to `/api/projects/{id}/runs`, and reads the finished run's events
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

### Requirement: AGENT-LOOP-020 — OpenAI provider adapter
`src/agent/providers/openai.py` SHALL provide `OpenAIProvider(api_key=None, model=DEFAULT_MODEL, client=None)` implementing
`LLMProvider` over the OpenAI Chat Completions API (optional extra `openai`, imported lazily). `complete` SHALL send the tool
specs as function tools and the history as chat messages (assistant tool calls as `tool_calls` with JSON-string arguments,
each tool result as a `role: "tool"` message carrying its `tool_call_id`), and SHALL return the first choice's text, its tool
calls (id, function name, parsed arguments) and the token usage (`prompt_tokens`, `completion_tokens`), calling `on_text` once
with the text when it is non-empty. Function arguments that are not a valid JSON object SHALL be mapped to an empty input so
the loop reports a tool failure instead of the run failing. Without a key or without the package the constructor SHALL raise
`ProviderUnavailable` with a message free of key material, before any client call.

#### Scenario: AGENT-LOOP-020.S1 — Response mapping with a stub client
- **WHEN** a stub client returns a choice with text and one function tool call (id, name, JSON arguments) plus usage counts, for a history holding a user message, an assistant message with a tool call and its tool result
- **THEN** `complete` returns that text, one tool call with the same id, name and parsed input, and the same usage, `on_text` received the text once, and the request holds the model, the function-style tool specs, the assistant `tool_calls` and a `tool` message with the matching `tool_call_id`

#### Scenario: AGENT-LOOP-020.S2 — Invalid function arguments become an empty input
- **WHEN** the stub client returns a tool call whose `arguments` string is not valid JSON
- **THEN** `complete` returns normally with that call carrying an empty input dict

#### Scenario: AGENT-LOOP-020.S3 — Missing key fails early
- **WHEN** `OpenAIProvider` is constructed without a key and `OPENAI_API_KEY` is unset
- **THEN** it raises a provider-unavailable error whose message contains no key material, and no client call is made

### Requirement: AGENT-LOOP-021 — OpenAI in the default composition
`create_default_app()` SHALL accept `TIMBER_PROVIDER=openai` (in addition to the values of AGENT-LOOP-011), reading the key from
`OPENAI_API_KEY` and the model from `TIMBER_MODEL` (default `gpt-4.1-mini`), building the `OpenAIProvider` lazily per run like the
Anthropic one. `/api/config` and `run.started` SHALL report provider `openai`, and `has_key` SHALL be true only when
`OPENAI_API_KEY` is set. Any other value SHALL still fail at startup with a `ValueError` naming `TIMBER_PROVIDER`.

#### Scenario: AGENT-LOOP-021.S1 — OpenAI without a key fails the run cleanly
- **WHEN** the app is created with provider `openai` and no `OPENAI_API_KEY`, and a run is started
- **THEN** the app started, `/api/config` returned provider `openai` with `has_key=false`, and the run ends with `run.finished(failed)` whose `error` is `ProviderUnavailable` and whose events contain no key material

#### Scenario: AGENT-LOOP-021.S2 — Key present is reported
- **WHEN** the app is created with provider `openai` and `OPENAI_API_KEY` set to a test value
- **THEN** `/api/config` returns `has_key=true` and the test value appears in no response

#### Scenario: AGENT-LOOP-021.S3 — Unknown provider still fails at startup
- **WHEN** the app is created with `TIMBER_PROVIDER` set to a value that is not `scripted`, `anthropic` or `openai`
- **THEN** `create_default_app()` raises a `ValueError` mentioning `TIMBER_PROVIDER`

### Requirement: AGENT-LOOP-030 — Cancellation at the provider-call boundary
In addition to AGENT-LOOP-007, the loop SHALL NOT call the provider when `cancelled()` is already true at the top of an
iteration (including the first), and SHALL end such a run with `run.finished(cancelled)`. If the run task is cancelled by
`asyncio` while the loop awaits the provider, the loop SHALL emit `run.finished(cancelled)` and re-raise `asyncio.CancelledError`.

#### Scenario: AGENT-LOOP-030.S1 — Already cancelled before the first provider call
- **WHEN** `cancelled()` returns true before the loop starts
- **THEN** the provider is never called, the only event is `run.finished` with status `cancelled` and `iterations` 0

#### Scenario: AGENT-LOOP-030.S2 — Task cancelled while awaiting the provider
- **WHEN** the asyncio task running the loop is cancelled while the provider call is pending
- **THEN** exactly one `run.finished(cancelled)` is emitted last and `CancelledError` propagates

### Requirement: AGENT-LOOP-031 — Non-streaming providers and empty turns
A provider that returns turn text without calling `on_text` SHALL still produce exactly one `assistant.delta` carrying the
whole text, followed by `assistant.message` with the same `message_id` and text. A turn with empty text SHALL emit no
`assistant.delta` and no `assistant.message` and SHALL NOT consume a message id.

#### Scenario: AGENT-LOOP-031.S1 — Text without streaming becomes one delta
- **WHEN** the provider returns the text `Hello there` and never calls `on_text`
- **THEN** one `assistant.delta` with text `Hello there` is emitted, followed by `assistant.message` with the same id and text

#### Scenario: AGENT-LOOP-031.S2 — Empty text emits nothing and keeps message ids dense
- **WHEN** the first turn has no text but one tool call and the second turn has text
- **THEN** no assistant event is emitted for the first turn and the second turn's message id is `msg-1`

### Requirement: AGENT-LOOP-032 — Tool execution details
A tool whose `run` returns an awaitable SHALL be awaited before its step is finished, and the awaited value SHALL be the
step output. A tool failure whose exception has an empty message SHALL be reported with the exception class name as its
`error`, so `step.finished.error` is never empty for a failed step (extends AGENT-LOOP-003).

#### Scenario: AGENT-LOOP-032.S1 — Async tool is awaited
- **WHEN** a tool is an `async` function returning `{"ok": true}`
- **THEN** its `step.finished` has status `ok` and output `{"ok": true}`

#### Scenario: AGENT-LOOP-032.S2 — Empty exception message falls back to the class name
- **WHEN** a tool raises `RuntimeError()` with no message
- **THEN** `step.finished` has status `error` and `error` equal to `RuntimeError`, and the observation carries the same text

### Requirement: AGENT-LOOP-033 — Anthropic provider construction edges
`AnthropicProvider` SHALL accept an injected `client` and then require neither an API key nor the `anthropic` package. When
no client is injected and the `anthropic` package cannot be imported, construction SHALL raise `ProviderUnavailable` whose
message does not contain the key.

#### Scenario: AGENT-LOOP-033.S1 — Injected client needs no key
- **WHEN** `AnthropicProvider(client=stub)` is constructed with `ANTHROPIC_API_KEY` unset
- **THEN** no error is raised and `complete` uses the stub

#### Scenario: AGENT-LOOP-033.S2 — Missing package fails with ProviderUnavailable
- **WHEN** an API key is given but importing `anthropic` fails
- **THEN** construction raises `ProviderUnavailable` and the message does not contain the key

### Requirement: AGENT-LOOP-034 — Anthropic request mapping edges
`AnthropicProvider.complete` SHALL send the configured `system` prompt as the request's `system` field only when one is set,
SHALL map a `user` message to `{"role": "user", "content": <text>}`, SHALL map an assistant message with empty text to
content blocks without a `text` block, and SHALL report the turn text to `on_text` as a single chunk (the adapter does not
stream) and not at all when the text is empty.

#### Scenario: AGENT-LOOP-034.S1 — System prompt is optional
- **WHEN** one provider is built with `system="Be brief"` and one without, and each completes a turn
- **THEN** the first request has `system` equal to `Be brief` and the second request has no `system` key

#### Scenario: AGENT-LOOP-034.S2 — User and empty-text assistant messages
- **WHEN** the history is a user message followed by an assistant message with no text and one tool call
- **THEN** the request carries the user content as a plain string and the assistant content as exactly one `tool_use` block

#### Scenario: AGENT-LOOP-034.S3 — One delta per turn
- **WHEN** the stub returns a text block and `on_text` is provided
- **THEN** `on_text` is called exactly once with the whole text; with an empty text block it is not called

### Requirement: AGENT-LOOP-035 — Scripted provider fallbacks
`ScriptedProvider` SHALL answer with the text `Done.` and no tool calls once its script is exhausted, and a script entry
that is a callable SHALL be invoked with the current message history and its returned turn used.

#### Scenario: AGENT-LOOP-035.S1 — Exhausted script
- **WHEN** a one-turn script is asked for a second turn
- **THEN** the second turn has text `Done.` and no tool calls

#### Scenario: AGENT-LOOP-035.S2 — Callable turn sees the history
- **WHEN** a script entry is a callable that echoes the number of messages it received
- **THEN** the returned turn's text contains that number

### Requirement: AGENT-LOOP-036 — Runner defaults and factory failures
`make_runner` called without a `budget` SHALL apply the default `Budget`. Any exception from `provider_factory` other than
`ProviderUnavailable` SHALL propagate out of the runner unchanged (the backend turns it into a failed run, BACKEND-API).

#### Scenario: AGENT-LOOP-036.S1 — Default budget applies
- **WHEN** a runner built without a budget drives a provider that requests a tool call on every turn
- **THEN** the run ends `budget_exceeded` after the default number of iterations

#### Scenario: AGENT-LOOP-036.S2 — Other factory errors propagate
- **WHEN** `provider_factory` raises `RuntimeError`
- **THEN** the runner raises `RuntimeError` and emits no `run.finished`

### Requirement: AGENT-LOOP-040 — OpenAI provider sends a system prompt
`OpenAIProvider` SHALL accept an optional `system` prompt. When one is set, `complete` SHALL send it as the first chat message
with `role: "system"` followed by the history; when none is set, the request SHALL contain no system message.

#### Scenario: AGENT-LOOP-040.S1 — System prompt leads the request
- **WHEN** an `OpenAIProvider` built with `system="Be brief"` completes a turn for a history that starts with a user message
- **THEN** the request's `messages` start with `{"role": "system", "content": "Be brief"}` followed by the user message

#### Scenario: AGENT-LOOP-040.S2 — No system message without a prompt
- **WHEN** an `OpenAIProvider` built without `system` completes a turn
- **THEN** no message in the request has role `system`

### Requirement: AGENT-LOOP-041 — Default composition wires the system prompt
`create_default_app()` SHALL build the Anthropic and OpenAI providers with `system` set to `SYSTEM_PROMPT`
(`src/agent/prompts.py`), and SHALL build the scripted provider exactly as before, without any prompt.

#### Scenario: AGENT-LOOP-041.S1 — Anthropic receives the prompt
- **WHEN** the app is created with provider `anthropic` and the runner's provider factory is called
- **THEN** the provider is constructed with `system` equal to `SYSTEM_PROMPT`

#### Scenario: AGENT-LOOP-041.S2 — OpenAI receives the prompt
- **WHEN** the app is created with provider `openai` and the runner's provider factory is called
- **THEN** the provider is constructed with `system` equal to `SYSTEM_PROMPT`

#### Scenario: AGENT-LOOP-041.S3 — Scripted provider is unchanged
- **WHEN** the app is created with provider `scripted` and the runner's provider factory is called
- **THEN** it returns a `ScriptedProvider` and no system prompt is involved

### Requirement: AGENT-LOOP-042 — The prompt states the modelling conventions
`SYSTEM_PROMPT` SHALL state the coordinate convention the tools use (units are millimetres, the y axis points up, the floor is
`y = 0`, a part's position is the centre of its shape) and the modelling rules (parts are boxes, cylinders or tapered legs and other
shapes are approximated and disclosed; a part is changed with the edit tools `move_part`, `resize_part`, `rename_part`,
`set_material` and `duplicate_part`, joined with `add_joint`; locked parts cannot be changed and only the user can unlock them;
geometry is built with tools, never described in place of building it).

#### Scenario: AGENT-LOOP-042.S1 — Coordinates and units
- **WHEN** the prompt text is inspected
- **THEN** it mentions millimetres, that the y axis points up, the floor at `y = 0` and that a position is the centre of the part

#### Scenario: AGENT-LOOP-042.S2 — Box-only modelling and editing
- **WHEN** the prompt text is inspected
- **THEN** it names the kinds `box`, `cylinder` and `tapered_leg`, the tools `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part` and `add_joint`, says that locked parts cannot be changed, and that tools are used instead of describing geometry

### Requirement: AGENT-LOOP-043 — The prompt states verification and communication rules
`SYSTEM_PROMPT` SHALL tell the assistant to keep parts from overlapping, to call `verify_design` after designing or changing
and fix `REPAIR` findings, to call a design verified only when the last `verify_design` returned `PASS` (naming the checks
that were not evaluated), to call `assess_readiness` before planning or designing and ask the user about every gap it reports
(one `ask_user` per gap, with a preview where a picture helps) instead of assuming, to assume only after the user chose to
skip the questions (then stating each assumption and recording it as an `inferred` requirement), to reply in the language the
user writes in, and to answer in a concrete, calm tone that says what was done and checked.

#### Scenario: AGENT-LOOP-043.S1 — Verification discipline
- **WHEN** the prompt text is inspected
- **THEN** it mentions overlapping parts, `verify_design`, `REPAIR`, and that "verified" may be claimed only after `PASS` with unevaluated checks named

#### Scenario: AGENT-LOOP-043.S2 — Communication rules
- **WHEN** the prompt text is inspected
- **THEN** it mentions `assess_readiness`, asking about gaps with `ask_user` instead of assuming, assuming only after a skip and recording assumptions as `inferred` requirements, replying in the user's language, and a concrete calm tone without enthusiasm

### Requirement: AGENT-LOOP-050 — Settings from environment and `.env`
`create_default_app()` SHALL load a dotenv file before reading its settings, using `python-dotenv` without overriding: the file is
the one named by the real environment variable `TIMBER_ENV_FILE`, else `.env` in the current working directory. A variable that is
set to a non-empty value in the real environment SHALL win over the same variable in the file. A missing file SHALL NOT be an
error. A variable set to the empty string (in the environment or the file) SHALL be treated as unset.

#### Scenario: AGENT-LOOP-050.S1 — Values from `.env` are used
- **WHEN** the working directory holds a `.env` with `TIMBER_PROVIDER=openai` and `OPENAI_API_KEY=<value>`, neither is set in the real environment, and `create_default_app()` is called
- **THEN** `/api/config` reports provider `openai` with `has_key` true and the response does not contain the key

#### Scenario: AGENT-LOOP-050.S2 — The real environment wins over `.env`
- **WHEN** `.env` says `TIMBER_PROVIDER=openai` while the real environment sets `TIMBER_PROVIDER=anthropic`
- **THEN** `/api/config` reports provider `anthropic`

#### Scenario: AGENT-LOOP-050.S3 — A missing `.env` is fine
- **WHEN** there is no `.env` in the working directory and no `TIMBER_ENV_FILE`
- **THEN** `create_default_app()` returns an app that reports the provider chosen by the default selection (AGENT-LOOP-060), here `openai` with `has_key` false

#### Scenario: AGENT-LOOP-050.S4 — `TIMBER_ENV_FILE` names another file; empty means unset
- **WHEN** `TIMBER_ENV_FILE` points at a file that sets `TIMBER_PROVIDER=openai`, `TIMBER_MODEL=` (empty) and `OPENAI_API_KEY=` (empty), while the working directory's own `.env` sets `TIMBER_PROVIDER=anthropic`
- **THEN** `/api/config` reports provider `openai` with `has_key` false, and a run started on it reports the default OpenAI model in `run.started`

### Requirement: AGENT-LOOP-051 — Run budget from the environment
`create_default_app()` SHALL build the runner's `Budget` from one variable per `Budget` field, named `TIMBER_<FIELD>` in upper case
(`TIMBER_MAX_ITERATIONS`, `TIMBER_MAX_TOOL_CALLS`); a variable that is unset or empty SHALL leave the field at its default. A value that
is not a positive integer SHALL fail startup with a `ValueError` that names the variable and does not contain the value.

#### Scenario: AGENT-LOOP-051.S1 — Budget limits are applied
- **WHEN** `TIMBER_MAX_ITERATIONS=3` and `TIMBER_MAX_TOOL_CALLS` is unset
- **THEN** the runner is built with a budget of 3 iterations and the default tool-call limit

#### Scenario: AGENT-LOOP-051.S2 — An invalid budget value fails startup
- **WHEN** `TIMBER_MAX_TOOL_CALLS=abc` (or `0`) while an API key is set
- **THEN** `create_default_app()` raises `ValueError` naming `TIMBER_MAX_TOOL_CALLS`, and the message contains neither the value nor the key

### Requirement: AGENT-LOOP-052 — On/off switches
`TIMBER_VERIFY` and `TIMBER_WARMUP` SHALL accept `on` or `off` (case-insensitive); unset or empty means `on`. Any other value SHALL
fail startup with a `ValueError` naming the variable and not containing the value.

#### Scenario: AGENT-LOOP-052.S1 — An unknown switch value fails startup
- **WHEN** `TIMBER_VERIFY=maybe`
- **THEN** `create_default_app()` raises `ValueError` naming `TIMBER_VERIFY` and not containing `maybe`

#### Scenario: AGENT-LOOP-052.S2 — Switch values are case-insensitive
- **WHEN** `TIMBER_VERIFY=OFF` and `TIMBER_WARMUP=Off`
- **THEN** the runner is built without a completion gate and no warm-up thread is started

### Requirement: AGENT-LOOP-053 — Default and overridden chat model
The model SHALL be `TIMBER_MODEL` when set to a non-empty value, else the provider's default: `claude-sonnet-5-5` for `anthropic`
and `gpt-4.1-mini` for `openai`. The chosen model SHALL be reported in `run.started`.

#### Scenario: AGENT-LOOP-053.S1 — Anthropic default model
- **WHEN** `TIMBER_PROVIDER=anthropic`, `TIMBER_MODEL` unset, a run is started
- **THEN** `run.started` reports model `claude-sonnet-5-5`

#### Scenario: AGENT-LOOP-053.S2 — OpenAI default model
- **WHEN** `TIMBER_PROVIDER=openai`, `TIMBER_MODEL` unset, a run is started
- **THEN** `run.started` reports model `gpt-4.1-mini`

#### Scenario: AGENT-LOOP-053.S3 — `TIMBER_MODEL` overrides the default
- **WHEN** `TIMBER_PROVIDER=openai` and `TIMBER_MODEL=gpt-4.1`
- **THEN** `run.started` reports model `gpt-4.1`

### Requirement: AGENT-LOOP-054 — Config errors never echo secrets
No startup error produced by reading the settings SHALL contain the value of any API key or of the offending variable.

#### Scenario: AGENT-LOOP-054.S1 — A bad setting next to a key does not leak the key
- **WHEN** `OPENAI_API_KEY` holds a recognisable value and `TIMBER_MAX_ITERATIONS=-1`
- **THEN** the `ValueError` from `create_default_app()` names `TIMBER_MAX_ITERATIONS` and does not contain the key value

### Requirement: AGENT-LOOP-060 — Default provider is a real one
When `TIMBER_PROVIDER` is unset or empty (after `.env` is loaded), `create_default_app()` SHALL choose `openai` if `OPENAI_API_KEY` is
set, else `anthropic` if `ANTHROPIC_API_KEY` is set, else `openai`. It SHALL NOT choose `scripted` by default. An explicit non-empty
`TIMBER_PROVIDER` SHALL always win, including `scripted`, which remains available as an offline demo provider.

#### Scenario: AGENT-LOOP-060.S1 — No provider and no key
- **WHEN** neither `TIMBER_PROVIDER` nor any API key is set
- **THEN** `/api/config` reports provider `openai` with `has_key` false

#### Scenario: AGENT-LOOP-060.S2 — Only an Anthropic key
- **WHEN** `TIMBER_PROVIDER` is unset and only `ANTHROPIC_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic` with `has_key` true

#### Scenario: AGENT-LOOP-060.S3 — Both keys prefer OpenAI
- **WHEN** `TIMBER_PROVIDER` is unset and both `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` are set
- **THEN** `/api/config` reports provider `openai` with `has_key` true

#### Scenario: AGENT-LOOP-060.S4 — An empty provider counts as unset
- **WHEN** `TIMBER_PROVIDER` is the empty string and only `ANTHROPIC_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic`

#### Scenario: AGENT-LOOP-060.S5 — An explicit provider wins
- **WHEN** `TIMBER_PROVIDER=anthropic` and only `OPENAI_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic` with `has_key` false

### Requirement: AGENT-LOOP-061 — No demo output without a key
With the default provider selection and no API key, starting a run SHALL end it with `run.finished(failed, error="ProviderUnavailable")`
and SHALL create no revision, so no scripted trace or answer is ever produced implicitly.

#### Scenario: AGENT-LOOP-061.S1 — A keyless default run fails and designs nothing
- **WHEN** the app is created with no provider and no key, a project is created, and a run is started
- **THEN** the run ends `failed` with error `ProviderUnavailable`, no event is a `step.started`, and the project has no current revision

### Requirement: AGENT-LOOP-100 — Steps carry the loop phase
The loop SHALL set `step.started.phase` from its own state: before any repair round a tool step is `understand` or `verify` when its `Tool.phase` hint says so and `design` otherwise, and the completion-gate step (kind `check`; it does not count toward `tool_calls` or the tool budget) is `verify`; in a repair round (after the gate returned REPAIR) a tool step is `diagnose` (hint `understand`), `verify_again` (hint `verify`) or `redesign` (no hint), and the next gate step is `verify_again`. The phase MUST NOT depend on model output.

#### Scenario: AGENT-LOOP-100.S1 — Phases before a repair round
- **WHEN** a run calls `get_project_summary` (hint `understand`), then `add_part`, and the gate runs
- **THEN** the three `step.started` events have phase `understand`, `design` and `verify`

#### Scenario: AGENT-LOOP-100.S2 — Phases in a repair round
- **WHEN** the gate returns REPAIR, then the model calls `get_project_summary`, `add_part`, and the gate runs again
- **THEN** those steps have phase `diagnose`, `redesign` and `verify_again`

### Requirement: AGENT-LOOP-101 — The agent's reason for a tool call is recorded
When a model turn has non-empty text and at least one tool call, the loop SHALL emit one `decision.recorded { decision_id, text }` (ids `dec-<n>`, deterministic per run, `text` = the turn's text) before the first `step.started` of that turn, and every tool step of that turn SHALL carry that `decision_id`. A turn without text, and the gate step, SHALL have `decision_id: null` and emit no decision.

#### Scenario: AGENT-LOOP-101.S1 — Decision precedes its steps
- **WHEN** a turn says "I'll add a base" and calls `add_part` twice
- **THEN** one `decision.recorded` with that text is emitted before the first `step.started`, and both steps carry its `decision_id`

#### Scenario: AGENT-LOOP-101.S2 — No text, no decision
- **WHEN** a turn calls a tool with empty text, and later the gate runs
- **THEN** no `decision.recorded` is emitted and the tool step and the gate step have `decision_id: null`

### Requirement: AGENT-LOOP-102 — Steps link the revision they created or checked
`step.finished.revision_id` SHALL be the id of the revision a mutating tool step created (equal to the `revision_id` of the `revision.created` that follows), and the id of the current revision for a gate step; it MUST be `null` for a step that neither created nor checked a revision.

#### Scenario: AGENT-LOOP-102.S1 — Mutating step links its revision
- **WHEN** `add_part` succeeds and creates revision 1
- **THEN** its `step.finished.revision_id` equals the `revision_id` of the following `revision.created`

#### Scenario: AGENT-LOOP-102.S2 — Gate step links the checked revision, read-only step none
- **WHEN** a read-only tool step finishes, and then the gate step finishes with revision 1 current
- **THEN** the read-only step has `revision_id: null` and the gate step has revision 1's id

### Requirement: AGENT-LOOP-070 — The harness rejects mutations of locked parts
`ProjectState` SHALL expose `update_part(part_id, changes, *, run_id, summary) -> (Part, Revision)` and SHALL raise `PartLocked` (a `PermissionError` subclass whose message names the part, says it is locked by the user and that only the user can unlock it) from `update_part` and `remove_part` when the part has `locked` true, and `PartNotFound` for an unknown id; the check SHALL happen before any revision is committed. `update_part` SHALL validate the changed part against the `Part` schema (an invalid change raises a validation error and commits nothing) and SHALL NOT allow changing `id` or `locked`. The rules SHALL be implemented once (`src/agent/parts_ops.py`) and used by `HandleProjectState` and `InMemoryProjectState`. The agent SHALL have no tool that unlocks a part. Because the loop turns a raised exception into an error observation, a rejected call SHALL end its step with `status="error"` carrying that message, no `revision.created` SHALL follow and the revision count SHALL be unchanged.

#### Scenario: AGENT-LOOP-070.S1 — remove_part of a locked part fails in a run and creates no revision
- **WHEN** a scripted run calls `remove_part` for a locked part of the current revision
- **THEN** the tool step finishes with `status="error"` whose message contains the part id and "locked", the run emits no `revision.created`, and the project still has the same revision number and parts

#### Scenario: AGENT-LOOP-070.S2 — update_part is guarded and validated at the port
- **WHEN** `update_part` is called on a locked part, on an unknown id, with `size_mm [0, 1, 1]`, and with `changes {"locked": false}` or `{"id": "P-009"}` on an unlocked part
- **THEN** the calls raise `PartLocked`, `PartNotFound`, a validation error, and a `ValueError` respectively, and no revision is committed by any of them

#### Scenario: AGENT-LOOP-070.S3 — Both state implementations share the rules
- **WHEN** the same sequence (update an unlocked part, then try to update and to remove a locked one) runs against `HandleProjectState` over a fake handle and against `InMemoryProjectState`
- **THEN** both commit exactly one revision for the first call, raise `PartLocked` for the other two, and leave identical parts

### Requirement: AGENT-LOOP-080 — Furniture edit tools act through the port
The tools `move_part` (`position_mm` or `delta_mm`, exactly one), `resize_part` (`size_mm`, centre kept), `rename_part`, `set_material` (`material`, optional `color`) and `duplicate_part` (`part_id`, `count` 1..20, `offset_mm`; copy `i` is placed at the source position plus `i` times the offset, is unlocked, has no joints and is named `<name> <i+1>`) SHALL change the design only through `ProjectState`, which gains `update_parts(changes: dict[part_id, dict], *, run_id, summary) -> (list[Part], Revision)` (atomic: all parts are checked, lock rules of AGENT-LOOP-070 apply to every named part, and one revision is committed; `update_part` is the single-part form) and `add_parts(specs, *, run_id, summary) -> (list[Part], Revision)` (one revision for all new parts, ids allocated by the port). A locked part may be duplicated (the source is not changed; copies are unlocked). Each successful call SHALL create exactly one revision and report the changed or created ids in `parts_changed`; a failed call (unknown id, invalid values, locked part) SHALL end its step with `status="error"`, create no revision and emit no `revision.created`.

#### Scenario: AGENT-LOOP-080.S1 — move_part moves absolutely or relatively
- **WHEN** `move_part` is called with `position_mm [10, 20, 30]` and then with `delta_mm [5, 0, -5]`, and once with both and once with neither
- **THEN** the first two create revisions placing the part at `[10, 20, 30]` and `[15, 20, 25]`, and the last two fail with no revision

#### Scenario: AGENT-LOOP-080.S2 — resize, rename and set_material change one field set each
- **WHEN** `resize_part`, `rename_part` and `set_material` (with and without `color`) are called on one part
- **THEN** each creates one revision in which only the named fields changed (a resize keeps `position_mm`), and `resize_part` with a non-positive size fails with no revision

#### Scenario: AGENT-LOOP-080.S3 — duplicate_part creates a pattern in one revision
- **WHEN** `duplicate_part` is called for part `P-001` at `[0, 100, 0]` with `count 3` and `offset_mm [0, 200, 0]`
- **THEN** one revision holds three new parts at y 300, 500 and 700, named "<name> 2" to "<name> 4", unlocked and without joints, and `parts_changed` lists the three new ids; `count 0` and `count 21` fail with no revision

#### Scenario: AGENT-LOOP-080.S4 — A locked part cannot be moved by the agent
- **WHEN** `move_part` runs in the loop for a locked part
- **THEN** the step finishes with `status="error"` whose message says the part is locked, no `revision.created` is emitted and the revision count is unchanged

### Requirement: AGENT-LOOP-081 — add_joint records a mirrored joint
`add_joint` (`part_id`, `with_part`, `kind` `tenon`/`dowel`/`screw`, `position_mm`, `axis`, `width_mm`, `length_mm`, optional `thickness_mm`) SHALL, in one revision, add a joint with the next free id (`J-001`, ...) to both parts: for a tenon `part_id` carries role `tenon` and `with_part` role `mortise`, for dowel and screw both carry `hole`. It SHALL fail with no revision when either part is unknown or locked or when both ids are equal. `add_joint` SHALL use `update_parts`, so both parts are lock-checked and one revision is committed. `remove_part` SHALL also remove the joints that name the removed part from the other parts, in the same revision, and SHALL refuse with `PartLocked` (no revision) when any part joined to the removed one is locked, so that the lock of a part is never bypassed through its joints.

#### Scenario: AGENT-LOOP-081.S1 — One revision, two mirrored records
- **WHEN** `add_joint` links `P-001` and `P-002` with a tenon, and then a dowel
- **THEN** each call creates one revision, both parts hold the joint with the same id (`J-001`, then `J-002`) and the roles `tenon`/`mortise` and `hole`/`hole`

#### Scenario: AGENT-LOOP-081.S2 — Locked, unknown or identical parts are rejected
- **WHEN** `add_joint` is called with a locked `with_part`, with an unknown id, and with `part_id == with_part`
- **THEN** every call fails with no revision

#### Scenario: AGENT-LOOP-081.S3 — Removing a part removes its joints from the partner
- **WHEN** a part joined to another unlocked part is removed, and later a part joined to a locked part is removed
- **THEN** the first removal's revision holds the partner with an empty `joints` list, and the second is refused with `PartLocked` and creates no revision

### Requirement: AGENT-LOOP-082 — ask_user waits for the user without spending budget
The tool `ask_user` (`question`, optional `options`, optional `preview` of READINESS-004) SHALL await the answer delivered through the `QuestionBroker` for its run and return `{"answer": "<text>"}`, except for the reserved skip answer, which returns `{"answer": "skipped", "instruction": "<text>"}` (READINESS-003). While it waits no provider call SHALL happen, so `usage.iterations` and `usage.tool_calls` count the question as one call only. Cancelling the run while it waits SHALL end the run `cancelled` with no dangling step, and not receiving an answer within the configured timeout (default 3600 s) SHALL end the step with `status="error"` ("no answer was received") as an observation the agent can continue from. The question, the options and the preview SHALL be the `input` of the step, so a client can render them.

#### Scenario: AGENT-LOOP-082.S1 — The run waits, then continues with the answer
- **WHEN** a scripted run calls `ask_user`, the answer "oak" is delivered after the step started, and the model then ends the turn
- **THEN** the step `ask_user` is running until the answer, finishes `ok` with `output.answer == "oak"`, the next provider turn sees the answer, and the run's usage is two iterations and one tool call

#### Scenario: AGENT-LOOP-082.S2 — Cancel while waiting
- **WHEN** the run is cancelled while `ask_user` waits
- **THEN** the step finishes with `status="error"` and error "cancelled", and the run ends `cancelled`

#### Scenario: AGENT-LOOP-082.S3 — Timeout is an observation
- **WHEN** no answer arrives within the timeout (set to 0.05 s in the test)
- **THEN** the step finishes `error` with "no answer was received" and the run goes on to its next turn

### Requirement: AGENT-LOOP-083 — The default composition offers the new tools and the question endpoint
`create_default_app()` SHALL register the tools of AGENT-LOOP-080 and 081 and `ask_user` next to the existing tools, create one `QuestionBroker` shared by `ask_user` and the answer endpoint (BACKEND-API-045), and describe all of them in the tool specs given to the provider.

#### Scenario: AGENT-LOOP-083.S1 — Tool specs and endpoint exist in the default app
- **WHEN** the default app is created with the scripted provider
- **THEN** the provider receives specs for `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part`, `add_joint`, `ask_user`, `add_part`, `remove_part`, `get_project_summary` and `verify_design`, and `POST /api/runs/{id}/answer` for an unknown run answers 404 (not 405 or a missing route)
