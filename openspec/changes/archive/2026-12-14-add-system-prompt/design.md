## Context

Both adapters already take their text from the neutral `ChatMessage` list; `AnthropicProvider` has an optional `system`
argument (AGENT-LOOP-034.S1). The prompt is a constant, so no new port is needed.

## Decisions

**Constructor argument, not a message in the history.** The loop's history stays provider-neutral (user, assistant, tool).
Each adapter places the prompt where its API wants it: OpenAI as the first chat message with `role: "system"`, Anthropic as
the top-level `system` field. A provider built without `system` sends nothing, so existing stub tests and the scripted
provider are unaffected.

**One prompt for both providers.** `create_default_app` passes `SYSTEM_PROMPT` to the provider factory; no env override.

**Pin properties, not wording.** Scenarios assert that the prompt contains the conventions the tools and the gate rely on
(coordinates, box-only, edit by remove and re-add, verification rules, communication rules) using key phrases. The exact prose
can be tuned without a spec change as long as those phrases stay.

## Risks

The prompt is unproven against a real model (no network in tests). Tool-calling quality of the chosen model is unmeasured;
the first live run may call for wording changes.
