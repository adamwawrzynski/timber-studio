## Why

The agent loop can only be exercised against the deterministic `ScriptedProvider` and an `AnthropicProvider` that has only
been tested with stubs. The user has an OpenAI API key generated for testing, so the same loop must also run against an
OpenAI chat model. That validates the web app's capture of real model text and tool calls end to end.

## What Changes

- New `OpenAIProvider` implementing the existing `LLMProvider` port with the `openai` SDK (Chat Completions, function tools),
  lazy import, key from `OPENAI_API_KEY`, model from `TIMBER_MODEL`.
- `TIMBER_PROVIDER` accepts `openai`; `/api/config` and `run.started` report it; `has_key` reflects `OPENAI_API_KEY`.
- `openai` added as an optional extra and to the dev group (so pyrefly resolves the lazy import in a clean `uv sync`).

Non-goals: token streaming, a system prompt, BYOK handling in the UI, any change to the loop, tools or events.
