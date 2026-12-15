## ADDED Requirements

### Requirement: AGENT-LOOP-084 — remove_joints removes joints from their parts in one revision
`remove_joints` (`joint_ids`, 1..50, no duplicates; optional `keep_dowels`, default false) SHALL, in one revision, remove each named joint from every part that holds it (normally both; a joint held by one part only is removed from that part, and only the holder's lock matters then). It SHALL fail with no revision when an id is held by no part or when any part holding a named joint is locked (AGENT-LOOP-070). The dowel part of a joint is defined here as a part of kind `cylinder` named `Dowel <joint_id>` (what `add_joint` creates when called with `with_dowel` true). Unless `keep_dowels` is true, for each named joint of kind `dowel` the tool SHALL also remove its dowel part in the same revision: no matching part is not an error (the result lists the joint in `dowels_missing`, the removed part ids in `dowels_removed`), more than one matching part SHALL fail the call with no revision and a message listing the matching part ids (to be removed with `remove_parts`), and a locked dowel part SHALL fail it with no revision. No part is removed for a joint that is not a dowel. With `keep_dowels` true the result lists the dowel parts that remain in `dowels_left`. Removing joints SHALL NOT change any other field of any part. `parts_changed` SHALL list the parts that lost a joint and the removed dowel parts. The call SHALL create exactly one revision (AGENT-LOOP-080).

#### Scenario: AGENT-LOOP-084.S1 — Several joints disappear from both parts in one revision
- **WHEN** `remove_joints` is called for `J-001` and `J-002`, which join `P-001` with `P-002` and `P-002` with `P-003`, while `J-003` also exists
- **THEN** one revision is created in which no part holds `J-001` or `J-002`, `J-003` and all other fields are unchanged, and `parts_changed` lists the three parts

#### Scenario: AGENT-LOOP-084.S2 — Unknown ids, bad lists and locked parts are rejected
- **WHEN** `remove_joints` is called with an id no part holds (together with a valid id), with an empty list, with 51 ids, with a repeated id, and for a joint whose partner part is locked
- **THEN** every call fails with no revision (the last with the `PartLocked` message)

#### Scenario: AGENT-LOOP-084.S3 — Dowel parts are removed in the same revision by default
- **WHEN** a joint was created with `add_joint(kind="dowel", with_dowel=true)` and `remove_joints` is called for it, and again (on a new design) with `keep_dowels` true
- **THEN** the first revision holds neither the joint nor the part `Dowel <joint_id>` and the result lists it in `dowels_removed`; the second holds the dowel part and lists it in `dowels_left`

#### Scenario: AGENT-LOOP-084.S4 — Dowel edge cases
- **WHEN** a dowel joint has no dowel part, another has a locked dowel part, another has two parts that match the dowel name, and a tenon joint is removed
- **THEN** the first is removed and listed in `dowels_missing`, the second and third fail with no revision (the third names both part ids), and the tenon joint is removed without removing any part

#### Scenario: AGENT-LOOP-084.S5 — A joint held by one part only can be removed
- **WHEN** one part holds `J-001` naming a second part, the second holds no such joint (the `mirror_missing` state), and `remove_joints` is called for `J-001`, also when the second part is locked
- **THEN** one revision is created in which no part holds `J-001`, in both cases

### Requirement: AGENT-LOOP-085 — update_joints edits joints on both of their parts
`update_joints` (`joint_ids`, 1..50, no duplicates, and at least one of `position_mm`, `delta_mm`, `axis`, `width_mm`, `length_mm`, `thickness_mm`) SHALL, in one revision, apply the given fields to each named joint on both parts that hold it, so the two records stay equal except for `role` and `with_part`. `delta_mm` adds an offset to each joint's own position (so joints can follow a `move_parts`); `position_mm` and `delta_mm` are mutually exclusive, and `position_mm` is allowed with exactly one joint id. `kind`, `role` and `with_part` SHALL NOT be changeable (to change a kind, remove the joint and add a new one) and `thickness_mm` cannot be cleared. Values SHALL be validated as for `add_joint`. It SHALL fail with no revision for no field, an unknown id, a joint held by one part only (the message says to use `remove_joints` and `add_joint`), or a locked part. For a joint of kind `dowel` and exactly one dowel part (AGENT-LOOP-084) the same revision SHALL also update that part to match the joint as `add_joint` creates it (`size_mm [width_mm, length_mm, width_mm]`, `position_mm`, `rotation_deg` for the axis); no dowel part is not an error (the joint is listed in `dowels_missing`), two matching parts or a locked dowel part SHALL fail the call with no revision. `parts_changed` SHALL list the parts that hold the joints and the updated dowel parts.

#### Scenario: AGENT-LOOP-085.S1 — Both records change together
- **WHEN** `update_joints` is called for `J-001` with `position_mm [0, 400, 0]` and `length_mm 30`
- **THEN** one revision is created in which both parts' `J-001` records have that position and length and still differ only in `role` and `with_part`

#### Scenario: AGENT-LOOP-085.S2 — delta_mm shifts several joints by their own positions
- **WHEN** `update_joints` is called for `J-001` (at y 100) and `J-002` (at y 300) with `delta_mm [0, 50, 0]`, and then for both with `position_mm`
- **THEN** the first call creates one revision with the joints at y 150 and y 350 on both parts each, the second fails with no revision

#### Scenario: AGENT-LOOP-085.S3 — Invalid calls create no revision
- **WHEN** `update_joints` is called with no field, with `width_mm 0`, with an unknown id, for a joint held by one part only, for a joint on a locked part, with both `position_mm` and `delta_mm`, and with 0 and 51 ids
- **THEN** every call fails with no revision

#### Scenario: AGENT-LOOP-085.S4 — A dowel part follows its joint
- **WHEN** `update_joints` changes the `position_mm` and `width_mm` of a dowel joint created with `with_dowel` true, and separately only its `axis`
- **THEN** the first revision holds the dowel part at the new position with `size_mm [width_mm, length_mm, width_mm]`, the second revision holds the dowel part with the rotation for the new axis

#### Scenario: AGENT-LOOP-085.S5 — Dowel part edge cases
- **WHEN** `update_joints` is called for a dowel joint with no dowel part, with a locked dowel part, and with two parts that match the dowel name
- **THEN** the first succeeds and lists the joint in `dowels_missing`, the other two fail with no revision

### Requirement: AGENT-LOOP-086 — edit_parts, remove_parts and move_parts edit several parts in one revision
`ProjectState` SHALL gain `edit_parts(changes, remove_ids, *, run_id, summary) -> Revision`, implemented once in `parts_ops.py` (so `HandleProjectState` and `InMemoryProjectState` share it). It SHALL check everything first and commit nothing on failure: an unknown id, a locked part (in `changes` or `remove_ids`), a change of `id` or `locked`, an invalid resulting part, an id in both `changes` and `remove_ids`, and a removed part that is joined to a locked part. "Joined" SHALL mean a locked part holds a joint naming the removed part, or the removed part holds a joint naming the locked part, so that no joint of a locked part is stripped, whichever side holds it (this also applies to `remove_part`, which shares the rule). On success it SHALL apply `changes` first, then remove the parts from that result and strip every joint that names a removed part from the remaining parts, and commit one revision. `remove_parts` (`part_ids`, 1..50, no duplicates) SHALL remove all named parts through it; `parts_changed` SHALL list the removed parts and the parts that lost a joint. `move_parts` (`moves`: 1..50 items, each `part_id` plus exactly one of `position_mm` and `delta_mm`, no repeated `part_id`) SHALL move all named parts through `update_parts`; like `move_part` it does not move joints (see `update_joints`). Any invalid item, unknown id or locked part SHALL fail the whole call with no revision.

#### Scenario: AGENT-LOOP-086.S1 — remove_parts is atomic
- **WHEN** `remove_parts` is called for three unlocked parts joined to each other and to a fourth, then for two parts of which one is locked, then for a part joined to a locked part, and with 0 ids, 51 ids, a repeated id and an unknown id
- **THEN** the first call creates one revision without the three parts and without any joint that named them, and `parts_changed` lists the three removed parts and the fourth; the locked cases fail with `PartLocked`, the others with a validation error, all with no revision

#### Scenario: AGENT-LOOP-086.S2 — move_parts moves absolutely and relatively in one revision
- **WHEN** `move_parts` is called with one absolute and one relative move, then with a repeated `part_id`, with an item that has both `position_mm` and `delta_mm`, with an unknown id, with 0 items and with 51 items
- **THEN** the first call creates one revision with both parts moved and `parts_changed` listing both, every other call fails with no revision

#### Scenario: AGENT-LOOP-086.S3 — Both state implementations share edit_parts
- **WHEN** the same sequence (edit one unlocked part and remove another in one call, then a call that names a locked part) runs against `HandleProjectState` over a fake handle and against `InMemoryProjectState`
- **THEN** both commit exactly one revision for the first call, raise `PartLocked` for the second, and leave identical parts

#### Scenario: AGENT-LOOP-086.S4 — Rules of edit_parts
- **WHEN** `edit_parts` is called with an id in both `changes` and `remove_ids`, with a change of `locked`, with an invalid size, and with a change on a part that is also the joint partner of a removed part
- **THEN** the first three raise errors and commit nothing, the last commits one revision in which the changed part has its change and has lost only the joints that named the removed part

#### Scenario: AGENT-LOOP-086.S5 — A lock cannot be bypassed through a one-sided joint
- **WHEN** a locked part `B` holds a joint that names an unlocked part `A` (and `A` holds no joint), and `remove_part` or `remove_parts` removes `A`
- **THEN** the call raises `PartLocked` and no revision is created

### Requirement: AGENT-LOOP-087 — get_contacts reports distances, overlaps and bounds of the bare parts
`get_contacts` (optional `part_id`, optional `within_mm`, default 5, 0 to 1000) SHALL be a read-only tool that builds the current revision with the geometry kernel with all joints stripped (as `joint_validity` does, so the numbers describe the parts' own shapes and match the bounds its rules use) and returns `{"pairs": [...], "bounds": {...}, "truncated": bool}`. It SHALL take the kernel and the `VerifyConfig` (its `contact_tolerance_mm` is the tolerance of `contact_area_mm2`, as in `connectivity`). `pairs` SHALL list every pair of parts (only pairs that include `part_id` when it is given) whose `distance_mm` is at most `within_mm`, each as `{"a", "b", "distance_mm", "overlap_mm3", "contact_area_mm2"}`, ordered by distance then ids and capped at 50 (`truncated` true when more exist). A pair of a dowel part (AGENT-LOOP-084) with a part its joint joins SHALL be omitted, because the dowel fills holes the bare build does not have. `bounds` SHALL map each part id appearing in `pairs`, or `part_id` itself when given, to `{"min_mm", "max_mm"}` in world coordinates. The tool SHALL run the kernel off the event loop, SHALL NOT create a revision (its step has `revision_id` null, AGENT-LOOP-102), SHALL carry the `Tool.phase` hint `understand` (the step phase follows AGENT-LOOP-100, so it is `diagnose` in a repair round), and SHALL end its step with `status="error"` for an unknown `part_id`, an out-of-range `within_mm`, no revision, or a kernel failure; the error message for a kernel failure SHALL be the message VERIFY-007 gives the contained checks: `geometry kernel unavailable` for `KernelUnavailable`, and only the exception class name for any other failure (`GeometryError` included), never the exception text. It is not subject to the approval, plan or readiness guards.

#### Scenario: AGENT-LOOP-087.S1 — Touching, overlapping and distant parts (stub kernel)
- **WHEN** `get_contacts` runs over a stub kernel that reports a shelf resting on a side panel (distance 0, contact area 400), two overlapping parts (overlap 50) and a part 200 mm away
- **THEN** the pairs list holds the touching and the overlapping pair with those numbers, ordered by distance then ids, and not the distant pair, and `bounds` holds the parts of the listed pairs

#### Scenario: AGENT-LOOP-087.S2 — Scoped, read-only, built without joints
- **WHEN** `get_contacts` is called with `part_id` of a part that carries a joint, and with a `part_id` that has no pair in range
- **THEN** the stub kernel's `build` received parts whose `joints` are empty, the first call returns only pairs that include that part, the second returns no pairs and still holds that part's bounds, neither creates a revision, and the steps are started with phase `understand` and have `revision_id` null

#### Scenario: AGENT-LOOP-087.S3 — Cap, dowel pairs and bad input
- **WHEN** more than 50 pairs are within range, a dowel part overlaps the two parts its joint joins, `within_mm` is -1 and 1001, the part id is unknown, there is no revision, and the stub kernel raises `KernelUnavailable` and `GeometryError`
- **THEN** exactly 50 pairs come back with `truncated` true, no pair holds the dowel part and the parts it joins, and every other call ends its step with `status="error"`, `KernelUnavailable` with `geometry kernel unavailable` and `GeometryError` with `GeometryError`

### Requirement: AGENT-LOOP-088 — The new tools are guarded, registered and described
`remove_joints`, `update_joints`, `remove_parts` and `move_parts` SHALL be returned by `furniture_tools()` and be in `MUTATING_TOOLS`, so "Ask before changes", the plan guard and the readiness guard apply to them exactly as to the other edit tools; `get_contacts` SHALL NOT be in `MUTATING_TOOLS`. `create_default_app()` SHALL register all five, and every registered tool that is not in `MUTATING_TOOLS` SHALL be on an explicit list of tools that do not change the project design (the read tools, `get_plan`, `set_plan`, `update_plan_step`, `assess_readiness`, `ask_user`, `verify_design`), so that a forgotten mutating tool fails a test. `SYSTEM_PROMPT` SHALL contain the sentences: remove or correct joints with `remove_joints` and `update_joints` instead of removing and re-adding a part; `remove_joints` removes a dowel's part too, so use it before removing a part that carries a dowel; use `remove_parts`, `move_parts` and `update_joints` for several parts or joints at once; read distances and bounds with `get_contacts` instead of computing them; joint positions do not follow `move_part` or `move_parts` (shift them with `update_joints` and `delta_mm`). `guidance_for` SHALL name `update_joints` in the `not_touching`, `off_part`, `too_long` and `too_wide` repair texts and `remove_joints` followed by `add_joint` in the `mirror_missing` text.

#### Scenario: AGENT-LOOP-088.S1 — Approval, plan and readiness guards cover the mutating tools
- **WHEN** autonomy is "ask" without an approval, and separately no plan was read and no readiness was assessed, and each of `remove_joints`, `update_joints`, `remove_parts` and `move_parts` is called; `get_contacts` is called as well
- **THEN** the mutating calls fail with `approval_required`, `plan_required` and `readiness_required` respectively and create no revision, `get_contacts` runs

#### Scenario: AGENT-LOOP-088.S2 — Registered and classified
- **WHEN** a scripted run on the default app reaches the provider and the tool specs it received are inspected
- **THEN** they hold all five tools, and every spec outside `MUTATING_TOOLS` is on the explicit list of non-design-changing tools

#### Scenario: AGENT-LOOP-088.S3 — Prompt and repair texts
- **WHEN** `SYSTEM_PROMPT` and `guidance_for` are inspected
- **THEN** the prompt contains the tool names `remove_joints`, `update_joints`, `remove_parts`, `move_parts`, `get_contacts` and the phrases "instead of removing and re-adding", "removes a dowel's part too", "do not follow `move_part` or `move_parts`", and the repair texts name the tools as stated

### Requirement: AGENT-LOOP-089 — add_joint does not reuse the id of a joint whose dowel part remains
`add_joint` SHALL allocate the next free id counting both the joints of the parts and the joint ids named by parts called `Dowel <joint_id>`, so a left-over dowel part never shares its id with a new joint.

#### Scenario: AGENT-LOOP-089.S1 — A left-over dowel part keeps its id taken
- **WHEN** the highest joint `J-003` was removed with `keep_dowels` true (its part `Dowel J-003` remains) and `add_joint` is called again
- **THEN** the new joint is `J-004`
