## ADDED Requirements

### Requirement: ASSEMBLY-001 — The plan puts the biggest part first and connected parts before loose ones
`plan_assembly(parts)` SHALL return one step per part. Step 1 is the part with the largest `size_mm` product (ties: lowest id) and has no motion. Each later step is the next not-yet-placed part that has a joint to an already placed part (ties: lowest id); when none has, the lowest `position_mm[1]` (y is up), then lowest id. The result depends only on the parts.

#### Scenario: ASSEMBLY-001.S1 — Order follows size and joints
- **WHEN** a table top `P-001` (largest), a leg `P-002` joined to it, a loose shelf `P-004` at y = 100 and a loose cap `P-003` at y = 700 are planned
- **THEN** the steps are `P-001`, `P-002`, `P-004`, `P-003`

#### Scenario: ASSEMBLY-001.S2 — An empty design has no steps
- **WHEN** an empty parts list is planned
- **THEN** the plan has no steps

### Requirement: ASSEMBLY-002 — Approach is a straight slide along one axis
A part with joints to placed parts SHALL approach along the joint `axis`, from the side away from the partner (compared by `position_mm` along that axis). All its placed-partner joints must agree on one direction. A part without such joints SHALL try the directions `-y` (lowered from above), `+x`, `-x`, `+z`, `-z`, `+y` in this order and use the first clear one. Each step records `direction` (unit vector of the motion) and `travel_mm` (a bound on the extent of the whole model along that axis, so the path starts outside it).

#### Scenario: ASSEMBLY-002.S1 — A tenoned leg moves along the joint axis
- **WHEN** a leg below a top is joined to it by a `y`-axis tenon
- **THEN** the leg step has `direction [0, 1, 0]` and a `travel_mm` that is at least the model's height

#### Scenario: ASSEMBLY-002.S2 — Joints that demand opposite approaches are inconclusive
- **WHEN** a shelf has `x`-axis dowel joints to two already placed panels, one on its left and one on its right
- **THEN** the shelf step has status `inconclusive` and reason `conflicting_directions`

#### Scenario: ASSEMBLY-002.S3 — Kinds outside the motion model are inconclusive
- **WHEN** a part's joint to a placed part is a `dovetail`, or the two centres coincide along the joint axis
- **THEN** its status is `inconclusive` with reason `unsupported_joint` or `no_direction`

#### Scenario: ASSEMBLY-002.S4 — A loose part takes the first clear direction
- **WHEN** a part with no joints is blocked when lowered from above and clear when slid in along `+x`
- **THEN** its step is `clear` with `direction [1, 0, 0]`

### Requirement: ASSEMBLY-003 — The motion check says only what it proved
Each step except the first SHALL carry `status`: `clear` when the kernel found no collision with the placed parts at the sampled positions (1 mm from the final pose, then evenly spaced up to `travel_mm`, no further apart than half the part's thinnest side and at most 200 of them; interference tolerance 1 mm³), `blocked` with `blocked_by` (the part id) when it did, and `inconclusive` with a `reason` otherwise: `kernel_unavailable`, `conflicting_directions`, `unsupported_joint` or `no_direction`. A `clear` step SHALL carry `samples`. The first step has status `clear` and no motion. The text shown to users for `inconclusive` is "not proven within the supported motion model" and the plan never claims a part is impossible to assemble.

#### Scenario: ASSEMBLY-003.S1 — Clear path
- **WHEN** a kernel reports no blocker for a step
- **THEN** the step is `clear` and `samples` is the number of sampled distances sent to the kernel (more than ten for a leg)

#### Scenario: ASSEMBLY-003.S2 — Blocked path names the blocker
- **WHEN** the kernel reports blocker `P-001` for a step
- **THEN** the step is `blocked` with `blocked_by "P-001"`

#### Scenario: ASSEMBLY-003.S3 — No kernel is not a failure
- **WHEN** the plan is requested with no kernel, or the build raises `KernelUnavailable` or `GeometryError`
- **THEN** every step after the first is `inconclusive` with reason `kernel_unavailable`, its direction is still given, and the request succeeds

#### Scenario: ASSEMBLY-003.S4 — A failing sweep is not a verdict
- **WHEN** the kernel raises `GeometryError` during a sweep
- **THEN** that step is `inconclusive` with reason `kernel_unavailable`

#### Scenario: ASSEMBLY-003.S5 — Thin parts are sampled densely
- **WHEN** a part 20 mm thick is planned
- **THEN** the sampled distances are at most 10 mm apart (or 200 samples, whichever limits first)

### Requirement: ASSEMBLY-004 — A step lists the joints and tools it needs
A step SHALL list `joint_ids` (its joints to placed parts) and `tools`, the union in a fixed order of: `drill` for `dowel` and `screw`, `screwdriver` for `screw`, `mallet` for `tenon` and `dovetail`, `glue` and `clamp` for a joint with `glue`.

#### Scenario: ASSEMBLY-004.S1 — Tools follow joint kinds
- **WHEN** a part is joined to placed parts by a glued dowel and a screw
- **THEN** its step lists both joint ids and the tools `["drill", "screwdriver", "glue", "clamp"]`

### Requirement: ASSEMBLY-005 — Assembly endpoint
`GET /api/projects/{id}/revisions/{n}/assembly` SHALL return `{revision_number, steps}` with each step `{index, part_id, direction, travel_mm, status, reason, blocked_by, samples, joint_ids, tools}` (`direction` and `travel_mm` null for the first step; absent values null). Kernel work SHALL run in a worker thread. The answer is cached per revision. An unknown project or revision is `404`.

#### Scenario: ASSEMBLY-005.S1 — Returns the plan
- **WHEN** the endpoint is requested for a revision with two parts
- **THEN** it answers `200` with two steps indexed `0` and `1`

#### Scenario: ASSEMBLY-005.S2 — Unknown revision
- **WHEN** the endpoint is requested for revision 99
- **THEN** it answers `404`
