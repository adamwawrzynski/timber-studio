## Why

`src/agent/prompts.py::SYSTEM_PROMPT` is dead code: `OpenAIProvider` sends no system message and `create_default_app` never
passes `system` to `AnthropicProvider`. A real model therefore only sees the tool specs, with no coordinate convention, no
instruction to build through tools, no verification discipline and no tone. The user wants to talk to the assistant with an
OpenAI or Anthropic key and get a design that is built, checked and honestly reported.

## What Changes

- `OpenAIProvider` accepts an optional `system` prompt and sends it as the first `role: "system"` message (like
  `AnthropicProvider` already does with its `system` field).
- `create_default_app` passes `SYSTEM_PROMPT` to both real providers; the scripted provider is unchanged.
- `SYSTEM_PROMPT` is rewritten as a short structured prompt: coordinates and units, box-only modelling, edit by remove and
  re-add, tools instead of prose, no overlapping parts, `verify_design` and `REPAIR` handling, a "verified" claim only after
  `PASS`, assumptions instead of many questions, the user's language, and a calm concrete tone.

Non-goals: per-project or user-editable prompts, prompt versioning, few-shot examples, a real-model run in CI.
