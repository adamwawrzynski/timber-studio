## ADDED Requirements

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
