## MODIFIED Requirements

### Requirement: AGENT-LOOP-042 — The prompt states the modelling conventions
`SYSTEM_PROMPT` SHALL state the coordinate convention the tools use (units are millimetres, the y axis points up, the floor is
`y = 0`, a part's position is the centre of its shape) and the modelling rules (parts are boxes, cylinders or tapered legs and other
shapes are approximated and disclosed; a part is changed with the edit tools `move_part`, `resize_part`, `rename_part`,
`set_material` and `duplicate_part`, joined with `add_joint`; locked parts cannot be changed and only the user can unlock them;
geometry is built with tools, never described in place of building it).

#### Scenario: AGENT-LOOP-042.S1 — Coordinates and units
- **WHEN** the prompt text is inspected
- **THEN** it mentions millimetres, that the y axis points up, the floor at `y = 0` and that a position is the centre of the part

#### Scenario: AGENT-LOOP-042.S2 — Box-only modelling and editing
- **WHEN** the prompt text is inspected
- **THEN** it names the kinds `box`, `cylinder` and `tapered_leg`, the tools `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part` and `add_joint`, says that locked parts cannot be changed, and that tools are used instead of describing geometry

## ADDED Requirements

### Requirement: AGENT-LOOP-080 — Furniture edit tools act through the port
The tools `move_part` (`position_mm` or `delta_mm`, exactly one), `resize_part` (`size_mm`, centre kept), `rename_part`, `set_material` (`material`, optional `color`) and `duplicate_part` (`part_id`, `count` 1..20, `offset_mm`; copy `i` is placed at the source position plus `i` times the offset, is unlocked, has no joints and is named `<name> <i+1>`) SHALL change the design only through `ProjectState`, which gains `update_parts(changes: dict[part_id, dict], *, run_id, summary) -> (list[Part], Revision)` (atomic: all parts are checked, lock rules of AGENT-LOOP-070 apply to every named part, and one revision is committed; `update_part` is the single-part form) and `add_parts(specs, *, run_id, summary) -> (list[Part], Revision)` (one revision for all new parts, ids allocated by the port). A locked part may be duplicated (the source is not changed; copies are unlocked). Each successful call SHALL create exactly one revision and report the changed or created ids in `parts_changed`; a failed call (unknown id, invalid values, locked part) SHALL end its step with `status="error"`, create no revision and emit no `revision.created`.

#### Scenario: AGENT-LOOP-080.S1 — move_part moves absolutely or relatively
- **WHEN** `move_part` is called with `position_mm [10, 20, 30]` and then with `delta_mm [5, 0, -5]`, and once with both and once with neither
- **THEN** the first two create revisions placing the part at `[10, 20, 30]` and `[15, 20, 25]`, and the last two fail with no revision

#### Scenario: AGENT-LOOP-080.S2 — resize, rename and set_material change one field set each
- **WHEN** `resize_part`, `rename_part` and `set_material` (with and without `color`) are called on one part
- **THEN** each creates one revision in which only the named fields changed (a resize keeps `position_mm`), and `resize_part` with a non-positive size fails with no revision

#### Scenario: AGENT-LOOP-080.S3 — duplicate_part creates a pattern in one revision
- **WHEN** `duplicate_part` is called for part `P-001` at `[0, 100, 0]` with `count 3` and `offset_mm [0, 200, 0]`
- **THEN** one revision holds three new parts at y 300, 500 and 700, named "<name> 2" to "<name> 4", unlocked and without joints, and `parts_changed` lists the three new ids; `count 0` and `count 21` fail with no revision

#### Scenario: AGENT-LOOP-080.S4 — A locked part cannot be moved by the agent
- **WHEN** `move_part` runs in the loop for a locked part
- **THEN** the step finishes with `status="error"` whose message says the part is locked, no `revision.created` is emitted and the revision count is unchanged

### Requirement: AGENT-LOOP-081 — add_joint records a mirrored joint
`add_joint` (`part_id`, `with_part`, `kind` `tenon`/`dowel`/`screw`, `position_mm`, `axis`, `width_mm`, `length_mm`, optional `thickness_mm`) SHALL, in one revision, add a joint with the next free id (`J-001`, ...) to both parts: for a tenon `part_id` carries role `tenon` and `with_part` role `mortise`, for dowel and screw both carry `hole`. It SHALL fail with no revision when either part is unknown or locked or when both ids are equal. `add_joint` SHALL use `update_parts`, so both parts are lock-checked and one revision is committed. `remove_part` SHALL also remove the joints that name the removed part from the other parts, in the same revision, and SHALL refuse with `PartLocked` (no revision) when any part joined to the removed one is locked, so that the lock of a part is never bypassed through its joints.

#### Scenario: AGENT-LOOP-081.S1 — One revision, two mirrored records
- **WHEN** `add_joint` links `P-001` and `P-002` with a tenon, and then a dowel
- **THEN** each call creates one revision, both parts hold the joint with the same id (`J-001`, then `J-002`) and the roles `tenon`/`mortise` and `hole`/`hole`

#### Scenario: AGENT-LOOP-081.S2 — Locked, unknown or identical parts are rejected
- **WHEN** `add_joint` is called with a locked `with_part`, with an unknown id, and with `part_id == with_part`
- **THEN** every call fails with no revision

#### Scenario: AGENT-LOOP-081.S3 — Removing a part removes its joints from the partner
- **WHEN** a part joined to another unlocked part is removed, and later a part joined to a locked part is removed
- **THEN** the first removal's revision holds the partner with an empty `joints` list, and the second is refused with `PartLocked` and creates no revision

### Requirement: AGENT-LOOP-082 — ask_user waits for the user without spending budget
The tool `ask_user` (`question`, optional `options`) SHALL await the answer delivered through the `QuestionBroker` for its run and return `{"answer": "<text>"}`. While it waits no provider call SHALL happen, so `usage.iterations` and `usage.tool_calls` count the question as one call only. Cancelling the run while it waits SHALL end the run `cancelled` with no dangling step, and not receiving an answer within the configured timeout (default 3600 s) SHALL end the step with `status="error"` ("no answer was received") as an observation the agent can continue from. The question and the options SHALL be the `input` of the step, so a client can render them.

#### Scenario: AGENT-LOOP-082.S1 — The run waits, then continues with the answer
- **WHEN** a scripted run calls `ask_user`, the answer "oak" is delivered after the step started, and the model then ends the turn
- **THEN** the step `ask_user` is running until the answer, finishes `ok` with `output.answer == "oak"`, the next provider turn sees the answer, and the run's usage is two iterations and one tool call

#### Scenario: AGENT-LOOP-082.S2 — Cancel while waiting
- **WHEN** the run is cancelled while `ask_user` waits
- **THEN** the step finishes with `status="error"` and error "cancelled", and the run ends `cancelled`

#### Scenario: AGENT-LOOP-082.S3 — Timeout is an observation
- **WHEN** no answer arrives within the timeout (set to 0.05 s in the test)
- **THEN** the step finishes `error` with "no answer was received" and the run goes on to its next turn

### Requirement: AGENT-LOOP-083 — The default composition offers the new tools and the question endpoint
`create_default_app()` SHALL register the tools of AGENT-LOOP-080 and 081 and `ask_user` next to the existing tools, create one `QuestionBroker` shared by `ask_user` and the answer endpoint (BACKEND-API-045), and describe all of them in the tool specs given to the provider.

#### Scenario: AGENT-LOOP-083.S1 — Tool specs and endpoint exist in the default app
- **WHEN** the default app is created with the scripted provider
- **THEN** the provider receives specs for `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part`, `add_joint`, `ask_user`, `add_part`, `remove_part`, `get_project_summary` and `verify_design`, and `POST /api/runs/{id}/answer` for an unknown run answers 404 (not 405 or a missing route)
