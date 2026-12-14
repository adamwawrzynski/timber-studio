## ADDED Requirements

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
