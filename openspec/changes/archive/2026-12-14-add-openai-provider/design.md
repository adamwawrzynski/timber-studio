## Context

`LLMProvider.complete(messages, tool_specs, on_text) -> AssistantTurn` is the only seam. `AnthropicProvider` is the model to
mirror (lazy import, injected `client` for tests, one `on_text` call per turn).

## Decisions

**Chat Completions, not Responses.** The port's neutral `ChatMessage`/`ToolCall`/`ToolResult` map 1:1 onto chat messages
(`assistant.tool_calls`, `role: "tool"` with `tool_call_id`). Responses would need a different item model for no gain here.

**Mapping.** Tools become `{"type":"function","function":{name,description,parameters}}`. An assistant message with tool calls
carries `tool_calls[{id,type:"function",function:{name,arguments: json string}}]`. Each tool result becomes one
`{"role":"tool","tool_call_id",content: json}` message (OpenAI has no `is_error`; the loop's error output dict is already in
the content). Usage maps `prompt_tokens`/`completion_tokens`.

**Malformed arguments** (model emitted invalid JSON) become an empty input dict, so the loop's own pydantic validation returns
a tool-failure observation the model can correct, instead of failing the whole run.

**Default model** `gpt-4.1-mini` (cheap, supports parallel function calling); override with `TIMBER_MODEL`.

**Secrets.** Same rules as AGENT-LOOP-009/010: missing key or package raises `ProviderUnavailable` with a fixed message; the
key is read only from the environment and is never put in messages, events or errors.

**Provider literal.** `"openai"` is added to the `Literal` in `Settings` and `RunStartedPayload`.
