## Why

UI v2 Phase 5.1: the user must be able to protect parts from the agent ("Lock shelf positions? [Lock] [No]", Flow C) and the protection must be **harness-enforced**, not a prompt request (`final-plan.md`; CLAUDE.md "harness enforces ... part locks"). The Parts list is also the accessible equivalent of the 3D scene.

## What Changes

- `Part.locked: bool = false` in the domain schema. Parts are stored as JSON, so older rows read back as unlocked and no table migration is needed.
- `POST /api/projects/{id}/parts/{part_id}/lock` `{locked}`: locking or unlocking is a project change, so it creates a **new revision** (`Lock P-003` / `Unlock P-003`) with the flag flipped; asking for the state a part already has changes nothing and answers the current revision. 404 for an unknown project or part, 409 while a run is active.
- `ProjectState` gains `update_part(part_id, changes, ...)` and raises `PartLocked` (a new port error) for any mutation of a locked part; `remove_part` raises it too. Both state implementations share the rules through `src/agent/parts_ops.py`, so no tool can bypass the lock. The loop already turns the exception into a tool error observation and creates no revision. The agent has no unlock tool: only the user (HTTP) can unlock.
- Web: a **Parts panel** (toggled from a button over the viewport, not a permanent panel) with keyboard navigation, visibility and lock toggles, per-part check status and selection synchronised with the 3D scene; lock rendering (`--lock` token, padlock marker, dashed outline) and a Lock / Unlock action on the selection card; a **lock suggestion** under the composer after a message that says some `@P-xxx` parts must stay as they are.

Out of scope: locks on joints, per-field locks, requirement-linked constraints, the viewport toolbar (M1 Phase 2.1).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `backend-api`: BACKEND-API-043 (lock endpoint), BACKEND-API-044 (locked flag round trip).
- `agent-loop`: AGENT-LOOP-070 (harness-enforced lock).
- `web-frontend`: WEB-FRONTEND-070 (parts panel), 071 (lock rendering and selection card), 072 (lock suggestion).

## Impact

`src/domain/models.py` (one field), `src/agent/{ports.py,state.py,testing.py,parts_ops.py (new)}`, `src/api/parts_routes.py` (new), `src/api/app.py` (one line), `web/src/parts/**` (new), `web/src/viewport/{PartsScene.tsx,partToMesh.ts,SelectionCard.tsx}`, `web/src/styles/tokens.css` (`--lock`), `web/src/App.tsx`, `i18n/en.ts`, `docs/design/event-contract.md`. The loop and the event schema are untouched.
No ADR: no earlier decision is reversed; `locked` is an additive field.
