## ADDED Requirements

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
