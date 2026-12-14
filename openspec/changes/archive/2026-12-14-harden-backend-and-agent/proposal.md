## Why

The "Known gaps" sections of `openspec/specs/agent-loop/architecture.md` and `openspec/specs/backend-api/architecture.md`
list code branches that exist and work but have no requirement or scenario, so nothing pins them. One of them is a latent
bug: the store accepts revisions and part-id allocations for a project that does not exist (a raw `TypeError` or an orphan
revision) because only the HTTP routes guard with 404.

## What Changes

- New scenarios (and requirements where the behavior was never written down) for: cancellation at the provider-call
  boundary, non-streaming providers and empty turns, async tools and empty exception messages, `AnthropicProvider`
  construction and request mapping edges, `ScriptedProvider` fallbacks, runner defaults and factory failures.
- Backend: unknown-run guards in `Store`, a non-numeric `Last-Event-ID` header, cancel edge cases, `ensure_finished` on an
  unknown run, and the store rejecting an unknown project (the one code fix: `KeyError` instead of a raw error / orphan row).

Non-goals: new features, new endpoints, provider streaming, any change to existing requirement text.

## Capabilities

### Modified Capabilities
- `agent-loop`: ADDED requirements AGENT-LOOP-030..035.
- `backend-api`: ADDED requirements BACKEND-API-020..023.

## Impact

`src/store/sqlite.py` (project-existence guard); tests only otherwise. No API or event-contract change.
