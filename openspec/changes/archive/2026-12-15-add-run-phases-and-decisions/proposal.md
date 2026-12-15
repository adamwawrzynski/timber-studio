## Why

The v2 agent log (UI plan Phase 1.1) needs a stable event schema: which phase of the loop a step belongs to, why the agent made a tool call, and which revision a step created or checked. Today `step.started.phase` is always `null`, so the Run card guesses phases and Trace/Replay/the step drawer have nothing to build on.

## What Changes

- `step.started` gets `phase` (`understand|plan|design|verify|diagnose|redesign|verify_again`, nullable) filled by the loop, and `decision_id` (nullable).
- New event `decision.recorded { decision_id, text }`: the model text that precedes a tool call, stored in the event log (never regenerated).
- `step.finished` gets `revision_id` (nullable): set when the step created a revision (mutating tool) or checked one (gate / `verify_design`).
- The loop derives phases from its own state (tool hint, repair round) and emits decisions; `Tool` gets an optional `phase` hint.
- Old stored runs (no new fields, no decision events) still validate and render.
- Web: types, run reducer (`decisions`, `decisionId`, `revisionId`), Run card grouping by recorded phase, fixtures; `event-contract.md` updated.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `agent-loop`: phases, decisions and revision links on steps (AGENT-LOOP-100..102)
- `backend-api`: event schema additions, backward compatible (BACKEND-API-100)
- `web-frontend`: reducer and run-card grouping use the new fields (WEB-FRONTEND-100, 101)

## Impact

`src/domain/events.py`, `src/agent/loop.py`, `src/agent/tools.py`, `src/agent/builtin_tools.py`, `src/verify/tool.py`, `web/src/api/types.ts`, `web/src/state/runReducer.ts`, `web/src/components/Chat/format.ts`, `docs/design/event-contract.md`, fixtures. No HTTP route changes; no migration (events are JSON, new fields are optional on read).
