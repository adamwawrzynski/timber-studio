# verification Specification

## Purpose
TBD - created by archiving change add-verification-gate. Update Purpose after archive.
## Requirements
### Requirement: VERIFY-001 — Verification reports are typed, revision-bound and self-describing
`src/verify/models.py` SHALL define `CheckStatus` (`PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE`, `STALE`), `Verdict` (`PASS`, `REPAIR`, `INCONCLUSIVE`), `CheckResult` (`check_id`, `status`, `required`, `message`, `part_ids` default `[]`, `details` default `{}`) and `VerificationReport` (`revision_id`, `revision_number`, `verdict`, `stale` default `false`, `summary`, `checks`). `summary` SHALL be a one-line human-readable text (the web run card shows `output.summary` as a step's short result). Only the listed enumeration values SHALL be accepted, and a report SHALL survive a JSON round trip unchanged.

#### Scenario: VERIFY-001.S1 — A report round-trips through JSON
- **WHEN** a report with two checks (one `PASS`, one `FAIL` with `part_ids` and `details`) is dumped with `model_dump(mode="json")` and validated again
- **THEN** the result equals the original, and `stale` is `false` and `part_ids` default to `[]` where they were omitted

#### Scenario: VERIFY-001.S2 — Unknown statuses and verdicts are rejected
- **WHEN** a check with `status="OK"` or a report with `verdict="FAIL"` is validated
- **THEN** validation fails with a validation error

### Requirement: VERIFY-002 — The verdict is a pure function of the check results
`decide(checks) -> Verdict` SHALL apply, in order: any `required` check with status `FAIL` gives `REPAIR`; otherwise any `required` check with status `INCONCLUSIVE`, `NOT_EVALUATED` or `STALE`, or a list that holds no required check at all (including an empty list), gives `INCONCLUSIVE`; otherwise `PASS`. `WARNING` and every non-required check, whatever its status, SHALL NOT influence the verdict. `PASS` therefore means "every required check passed"; the non-required `NOT_EVALUATED` checks (VERIFY-006) are listed in the report so a `PASS` never claims more than was verified.

#### Scenario: VERIFY-002.S1 — Warnings and non-required checks do not block a pass
- **WHEN** every required check is `PASS`, one required check is `WARNING`, and two non-required checks are `NOT_EVALUATED` and `FAIL`
- **THEN** the verdict is `PASS`

#### Scenario: VERIFY-002.S2 — A failing required check demands repair, even next to an inconclusive one
- **WHEN** one required check is `FAIL` and another required check is `INCONCLUSIVE`
- **THEN** the verdict is `REPAIR`

#### Scenario: VERIFY-002.S3 — An inconclusive required check without failures is inconclusive
- **WHEN** one required check is `INCONCLUSIVE` and the rest are `PASS`, and separately when one required check is `NOT_EVALUATED`
- **THEN** both verdicts are `INCONCLUSIVE`

#### Scenario: VERIFY-002.S4 — Nothing verified is not a pass
- **WHEN** the list of checks is empty, and when only non-required checks are present with status `FAIL`
- **THEN** both verdicts are `INCONCLUSIVE` (no required check was evaluated)

### Requirement: VERIFY-003 — schema_validity and geometry_validity
The engine SHALL report the required check `schema_validity`: `FAIL` when the revision has no parts, when part ids are not unique, or when a part does not re-validate against the `Part` schema (so the gate does not trust that the data was validated on the way in); otherwise `PASS`. It SHALL report the required check `geometry_validity`: `PASS` when the kernel builds every part and every part has `is_valid` true and a positive volume; `FAIL` with the offending `part_ids` otherwise, including when the kernel raises `GeometryError` (the error's part id is reported). When `schema_validity` is `FAIL`, every check that needs the kernel SHALL be `NOT_EVALUATED` with a message naming the blocking check.

#### Scenario: VERIFY-003.S1 — A well-formed design passes both checks
- **WHEN** a revision with three valid, non-overlapping boxes is verified with the real kernel
- **THEN** `schema_validity` and `geometry_validity` are `PASS`

#### Scenario: VERIFY-003.S2 — An empty design fails and blocks the kernel checks
- **WHEN** a revision with no parts is verified
- **THEN** `schema_validity` is `FAIL`, `geometry_validity`, `part_interference` and `connectivity` are `NOT_EVALUATED`, and the verdict is `REPAIR`

#### Scenario: VERIFY-003.S3 — Invalid or duplicate parts fail schema validity by id
- **WHEN** a revision contains a part with `size_mm [0, 10, 10]` (built without validation) and another revision contains two parts with the same id
- **THEN** `schema_validity` is `FAIL` in both, with `part_ids` naming the invalid part and the duplicated id respectively

#### Scenario: VERIFY-003.S4 — A kernel GeometryError is a geometry failure naming the part
- **WHEN** the kernel (a test double) raises `GeometryError` for part `P-002`
- **THEN** `geometry_validity` is `FAIL` with `part_ids == ["P-002"]` and the model-dependent checks after it are `NOT_EVALUATED`

### Requirement: VERIFY-004 — part_interference rejects forbidden penetration but allows contact
The required check `part_interference` SHALL evaluate every unordered pair of parts with `common_volume_mm3`. A pair whose overlap exceeds `VerifyConfig.interference_tolerance_mm3` (default 1.0) SHALL make the check `FAIL`; the `part_ids` SHALL list every part involved, `details.pairs` SHALL list `{a, b, volume_mm3}` per offending pair and the message SHALL name the first pair and its volume. Touching faces (overlap 0) and a design with one part SHALL be `PASS`.

#### Scenario: VERIFY-004.S1 — Overlapping parts fail with the pair and the volume
- **WHEN** parts `P-001` and `P-002`, two `100 × 100 × 100` boxes 50 mm apart along x, are verified
- **THEN** `part_interference` is `FAIL`, `part_ids == ["P-001", "P-002"]`, `details.pairs[0].volume_mm3` is 500 000 and the verdict is `REPAIR`

#### Scenario: VERIFY-004.S2 — Face contact is allowed
- **WHEN** two `100 × 100 × 100` boxes whose faces touch, and a single-part design, are verified
- **THEN** `part_interference` is `PASS` in both

#### Scenario: VERIFY-004.S3 — Overlap below the tolerance is ignored
- **WHEN** two boxes overlap by 0.5 mm³ and the tolerance is the default
- **THEN** `part_interference` is `PASS`

### Requirement: VERIFY-005 — connectivity finds floating parts
The required check `connectivity` SHALL build a graph over the parts with an edge when two parts overlap by more than `interference_tolerance_mm3`, or when `distance_mm` is at most `VerifyConfig.contact_tolerance_mm` (default 0.5) AND `contact_area_mm2` (parallel faces within that tolerance) is at least `VerifyConfig.min_contact_area_mm2` (default 100), so edge or corner touching is not a joint, and SHALL be `PASS` when the graph has one connected component (a single part qualifies). Otherwise it SHALL be `FAIL`, `details.components` listing the components (largest first, ids sorted within a component) and `part_ids` listing the parts outside the largest component (ties: the component with the smallest first id is kept).

#### Scenario: VERIFY-005.S1 — A touching chain is connected
- **WHEN** three boxes touch end to end along x
- **THEN** `connectivity` is `PASS`

#### Scenario: VERIFY-005.S2 — A floating part is reported
- **WHEN** two touching boxes `P-001`, `P-002` and a third box `P-003` 50 mm away from both are verified
- **THEN** `connectivity` is `FAIL`, `details.components == [["P-001", "P-002"], ["P-003"]]` and `part_ids == ["P-003"]`

#### Scenario: VERIFY-005.S3 — The contact tolerance is inclusive
- **WHEN** two boxes are 0.4 mm apart, and two others are 0.6 mm apart, with the default tolerance
- **THEN** the first design is `PASS` and the second is `FAIL`

#### Scenario: VERIFY-005.S4 — Edge or corner contact does not connect
- **WHEN** a box touches another only along an edge, or only at a corner
- **THEN** `connectivity` is `FAIL` and `part_ids` names that box

#### Scenario: VERIFY-005.S5 — A tiny face contact is not a joint
- **WHEN** a 5 x 5 mm end face (25 mm2) rests against another box, and then a 20 x 20 mm one (400 mm2)
- **THEN** `connectivity` is `FAIL` for the first and `PASS` for the second

### Requirement: VERIFY-006 — Checks that are not implemented yet are listed as NOT_EVALUATED
Every report SHALL end with the non-required check `structural_analysis` with status `NOT_EVALUATED` and the message "no analysis exists yet", so that a `PASS` verdict never implies it was checked. `external_dimensions` SHALL be `NOT_EVALUATED` (non-required, message "no dimension requirements are recorded yet") whenever `VerifyConfig.dimension_targets` is empty (VERIFY-016). The order of all checks in a report SHALL be: `schema_validity`, `geometry_validity`, `part_interference`, `connectivity`, `joint_validity`, `fastening`, `external_dimensions`, `stock_fit`, `tool_access`, `structural_analysis`. When `schema_validity` fails, `geometry_validity`, `part_interference`, `connectivity`, `joint_validity`, `fastening`, `external_dimensions`, `stock_fit` and `tool_access` SHALL all be `NOT_EVALUATED` with a message naming `schema_validity` (this extends the kernel-check blocking of VERIFY-003 to the checks added by VERIFY-013..016).

#### Scenario: VERIFY-006.S1 — Unevaluated areas are visible
- **WHEN** a valid design without joints and without dimension targets is verified
- **THEN** the report holds the ten checks in the stated order, `external_dimensions` and `structural_analysis` are `NOT_EVALUATED` with `required` false, `joint_validity` and `fastening` are `PASS`, and the verdict is `PASS`

### Requirement: VERIFY-007 — The engine is deterministic, independent of the LLM and fails safe
`verify_revision(revision, kernel, config=VerifyConfig()) -> VerificationReport` SHALL be synchronous and SHALL NOT import `src.agent`, any LLM provider or any network library, so no model output can influence it. The same revision SHALL always produce an equal report. When the kernel raises `KernelUnavailable`, the kernel-dependent checks SHALL be `INCONCLUSIVE` with the message `geometry kernel unavailable` while `schema_validity` is still evaluated. When a check raises any other exception, that check SHALL be `INCONCLUSIVE` with the exception **class name** as message (never its text) and the remaining checks SHALL still run.

#### Scenario: VERIFY-007.S1 — Same input, same report, no agent code involved
- **WHEN** the same revision is verified twice in one process, and `src.verify` is imported in a fresh interpreter
- **THEN** the reports are equal, and neither `src.agent*` nor `anthropic`/`openai`/`httpx` modules are loaded

#### Scenario: VERIFY-007.S2 — An unavailable kernel yields an inconclusive verdict
- **WHEN** the kernel (a test double) raises `KernelUnavailable`
- **THEN** `schema_validity` is `PASS`, `geometry_validity`, `part_interference` and `connectivity` are `INCONCLUSIVE` with the message `geometry kernel unavailable`, and the verdict is `INCONCLUSIVE`

#### Scenario: VERIFY-007.S3 — A crashing check is contained and does not leak its message
- **WHEN** a test-double kernel's `distance_mm` raises `RuntimeError("secret-token")`
- **THEN** `connectivity` is `INCONCLUSIVE` with the message `RuntimeError`, the report contains the other six checks with their normal statuses, and `secret-token` appears nowhere in the report

### Requirement: VERIFY-008 — Verification results go stale when the design changes
A report SHALL describe exactly one revision (`revision_id`). `mark_stale(report, current_revision_id)` SHALL return the report unchanged when the ids are equal and otherwise a copy with `stale = true`, every check status `STALE`, verdict `INCONCLUSIVE` and a regenerated `summary`; it SHALL NOT mutate its input. `GET /api/projects/{id}/verification` SHALL answer `{revision_number, report, stale}`: `report` is the most recent `step.finished` of a step named `verify_design` with status `ok` and an `output` that validates as a `VerificationReport` (searching the project's runs newest first and each run's events newest first), passed through `mark_stale` against the project's current revision; `revision_number` is the current revision's number or `null`; `stale` mirrors `report.stale`. With no such report `report` is `null` and `stale` is `false`; an unknown project is `404 {detail}`. The endpoint SHALL not run any check itself.

#### Scenario: VERIFY-008.S1 — mark_stale is pure and idempotent on current reports
- **WHEN** a report for revision `R1` is marked against `R1`, then against `R2`
- **THEN** the first result equals the input, the second has `stale` true, all checks `STALE`, verdict `INCONCLUSIVE`, and the original object is unchanged

#### Scenario: VERIFY-008.S2 — The endpoint returns the report of the current revision
- **WHEN** a project's latest run stored a verification report for its current revision and `GET /api/projects/{id}/verification` is requested
- **THEN** the answer has that report with `stale` false and `revision_number` equal to the current revision's number

#### Scenario: VERIFY-008.S3 — A newer revision invalidates the stored report
- **WHEN** a further revision is committed after the report was stored
- **THEN** the endpoint answers the same report with `stale` true and every check `STALE`, and `revision_number` is the new revision's number

#### Scenario: VERIFY-008.S4 — No report and unknown project
- **WHEN** the endpoint is requested for a project with revisions but no verification step, and for an unknown project
- **THEN** the first answer has `report: null` and `stale: false`, the second is 404

#### Scenario: VERIFY-008.S5 — Malformed or failed verification steps are ignored
- **WHEN** a newer `verify_design` step finished with `status="error"` and an older one finished `ok` with a valid report
- **THEN** the endpoint returns the older valid report

### Requirement: VERIFY-009 — The agent can call verify_design, and the project-state port exposes the current revision
`src/verify/tool.py` SHALL provide `verify_design_tool(kernel, config)` returning a `Tool` named `verify_design` with no input. It SHALL read the current revision through the `ProjectState` port, run `verify_revision` in a worker thread, and return `VerificationReport.model_dump(mode="json")` as the step output; it SHALL create no revision. With no revision yet it SHALL fail with a tool error `no revision to verify`. The `ProjectState` protocol SHALL gain `current_revision() -> Revision | None`, implemented by `HandleProjectState` (delegating to the handle) and `InMemoryProjectState`.

#### Scenario: VERIFY-009.S1 — The tool reports on the current design
- **WHEN** the tool runs against an in-memory project holding two overlapping boxes
- **THEN** its output validates as a `VerificationReport` with verdict `REPAIR` and `part_interference` `FAIL`

#### Scenario: VERIFY-009.S2 — The tool is read-only
- **WHEN** the tool runs through `run_agent` after one `add_part`
- **THEN** exactly one `revision.created` exists in the run (from `add_part`) and the `verify_design` step emits none

#### Scenario: VERIFY-009.S3 — No revision, tool error
- **WHEN** the tool runs against an empty project
- **THEN** the step finishes with `status="error"` and error `no revision to verify`

#### Scenario: VERIFY-009.S4 — The port exposes the current revision
- **WHEN** `HandleProjectState.current_revision()` and `InMemoryProjectState.current_revision()` are called with and without revisions
- **THEN** they return the handle's / state's latest `Revision`, or `None` when there is none

### Requirement: VERIFY-010 — A completion gate makes the harness, not the agent, decide
`run_agent` SHALL accept an optional `gate: CompletionGate | None` (default `None`). The `CompletionGate` protocol (in `src/agent/ports.py`) has `max_repair_rounds: int` and `async check(project) -> GateOutcome`, where `GateOutcome` carries `verdict` (`PASS` | `REPAIR` | `INCONCLUSIVE`), `report` (JSON dict) and `feedback` (text). When the model ends a turn without tool calls, a gate is set and at least one revision was created in this run, the loop SHALL (after a cancellation check) emit `step.started` (`kind="check"`, `name="verify_design"`, `phase=null`, `input={}`), await `gate.check(project)` and emit `step.finished` with `output = report`. Then: `PASS` or `INCONCLUSIVE` finishes the run `completed`; `REPAIR` with repair rounds left appends the `feedback` as a user message, counts one round and continues the loop (consuming an iteration of the normal budget); `REPAIR` with no rounds left finishes the run `completed` (the failing report stays in the log). If `gate.check` raises, the step finishes with `status="error"` and the run finishes `completed`. Check steps SHALL NOT count toward `max_tool_calls`. Runs without a gate, and runs that created no revision, SHALL behave exactly as before. `src/verify/gate.py::VerificationGate(kernel, config, max_repair_rounds=2)` SHALL implement the protocol by running `verify_revision` on the current revision in a worker thread, with `feedback` built deterministically from the failing and inconclusive required checks (one line per check: `check_id: status - message`).

#### Scenario: VERIFY-010.S1 — Without a gate nothing changes
- **WHEN** a run that adds a part is executed without a gate
- **THEN** no step has `kind="check"` and the events equal those of the pre-gate loop

#### Scenario: VERIFY-010.S2 — A chat-only run is not gated
- **WHEN** a run in which the model answers with text and creates no revision is executed with a gate
- **THEN** the gate is not called and no check step is emitted

#### Scenario: VERIFY-010.S3 — A passing design completes after one check step
- **WHEN** the model adds a valid part and then ends its turn, with a gate that returns `PASS`
- **THEN** the events contain the `add_part` step, `revision.created`, one check step (started and finished, `kind="check"`, output holding the report) and then `run.finished(completed)`

#### Scenario: VERIFY-010.S4 — A REPAIR verdict feeds the report back and the agent fixes the design
- **WHEN** the model adds two overlapping parts and ends its turn, the gate returns `REPAIR` once and `PASS` after the model replaced one part
- **THEN** the second provider turn receives the feedback as the last user message, the run holds two check steps (`REPAIR`, then `PASS`) with consecutive `step-<n>` ids and finishes `completed`

#### Scenario: VERIFY-010.S5 — Repair rounds are bounded
- **WHEN** the gate always returns `REPAIR` and `max_repair_rounds` is 1
- **THEN** exactly two check steps are emitted (the initial one and one after the single repair round) and the run finishes `completed`

#### Scenario: VERIFY-010.S6 — A crashing gate does not crash the run
- **WHEN** `gate.check` raises
- **THEN** the check step finishes with `status="error"` and the run finishes `completed`

#### Scenario: VERIFY-010.S7 — The normal budget still bounds repair
- **WHEN** the gate always returns `REPAIR`, `max_repair_rounds` is large and `max_iterations` is small
- **THEN** the run finishes `budget_exceeded`

#### Scenario: VERIFY-010.S8 — Cancellation wins over the gate
- **WHEN** the run is cancelled before the model's final turn is gated
- **THEN** the gate is not called, no check step is emitted and the run finishes `cancelled`

#### Scenario: VERIFY-010.S9 — The real gate builds feedback from failing checks
- **WHEN** `VerificationGate.check` runs on a project with overlapping boxes
- **THEN** the outcome verdict is `REPAIR`, the report validates as a `VerificationReport`, and `feedback` contains a line starting with `part_interference: FAIL`

### Requirement: VERIFY-011 — The default application wires the kernel, the gate and the demo repair story
`create_default_app()` SHALL construct one `CadQueryKernel`, pass it to `create_app(kernel=...)`, register the `verify_design` tool next to the demo tools, create a `VerificationGate` with the default two repair rounds unless the environment variable `TIMBER_VERIFY` is `off` (the tool stays available), and start a daemon thread that triggers the kernel's import so the first request is not slow. The app SHALL still start and runs SHALL still complete when the kernel cannot be imported (the gate then reports `INCONCLUSIVE`). The scripted demo `ScriptedProvider.plant_stand()` SHALL keep its first four turns (so a run without a gate is unchanged) and gain two more: after a repair feedback it removes the three shelves (`P-004`..`P-006`, which intersect the uprights because they are 300 mm wide) and adds three 220 mm wide shelves, then summarises with the correct part count (six), so that a gated demo run shows `REPAIR` then `PASS`.

#### Scenario: VERIFY-011.S1 — The scripted demo repairs itself and ends verified
- **WHEN** the default app runs the scripted demo with the real kernel and the project's verification is then requested
- **THEN** the run holds two check steps (`REPAIR` then `PASS`), the final revision has six parts, the last `assistant.message` mentions six parts, and `GET .../verification` returns that `PASS` report with `stale` false

#### Scenario: VERIFY-011.S2 — The gate can be switched off
- **WHEN** the app is created with `TIMBER_VERIFY=off` and the demo runs
- **THEN** the run emits no check step and the `verify_design` tool is still listed among the provider's tool specs

#### Scenario: VERIFY-011.S3 — A broken kernel degrades to INCONCLUSIVE, not a crash
- **WHEN** the kernel import is made to fail and the demo runs
- **THEN** the check step reports verdict `INCONCLUSIVE`, the run finishes `completed` and the app kept serving `/api/health`

#### Scenario: VERIFY-011.S4 — The demo without a gate is unchanged
- **WHEN** `plant_stand()` is run through `run_agent` without a gate
- **THEN** the run ends after the fourth turn with the same parts, steps and text as before this change

### Requirement: VERIFY-012 — The verification report of any revision can be read
`GET /api/projects/{id}/revisions/{n}/verification` SHALL answer `{revision_number, report, stale}` where `report` is the newest successful `verify_design` step output that validates as a `VerificationReport` (as VERIFY-008.S5 requires of the latest report) over the project's stored runs whose `revision_id` is the id of revision `n`, or `null` when that revision was never verified, and `stale` is always `false` (a report is bound to its own revision; it is the project-level `GET /verification` that reports staleness against the current revision). The report SHALL be derived from stored events only: no check runs on the request. An unknown project or revision SHALL answer 404. `latest_report` SHALL keep its behaviour.

#### Scenario: VERIFY-012.S1 — An older revision keeps its own report
- **WHEN** revision 1 was verified with verdict `REPAIR` in a run, revision 2 was verified with `PASS` in a later run, and the verification of revision 1 is requested
- **THEN** the answer holds revision 1's `REPAIR` report with `stale` false, and the project-level `GET /verification` still answers revision 2's report

#### Scenario: VERIFY-012.S2 — A revision that was never verified has no report
- **WHEN** a restored revision (created without any verification) is requested
- **THEN** the answer is `report: null`, `stale: false` and no check was run

#### Scenario: VERIFY-012.S3 — Unknown targets are 404
- **WHEN** the verification is requested for an unknown project and for an unknown revision
- **THEN** both answers are 404

### Requirement: VERIFY-013 — joint_validity checks every declared joint
Unless blocked by a failing `schema_validity` (VERIFY-006), the required check `joint_validity` SHALL be `PASS` with the message "no joints are modelled" when no part has a joint, and otherwise evaluate each joint id once, against a build of the same parts without joints (so the bounding boxes are the parts' own): the partner part exists and differs from the part; the partner holds a mirror joint with the same id and `kind` that names the part back; the two parts touch (`distance_mm ≤ contact_tolerance_mm`); `position_mm` lies inside both bounding boxes (within the contact tolerance); half of `length_mm` is at most the extent of each part along `axis`; and `max(width_mm, thickness_mm or width_mm)` is at most the smaller of the two other extents of each part. A failing joint SHALL make the check `FAIL` with `part_ids` of both parts and `details.joints` listing `{joint_id, rule}`; the message SHALL name the first failing joint id and its rule.

#### Scenario: VERIFY-013.S1 — No joints is a vacuous pass, a valid joint passes
- **WHEN** a design without joints and a design with a valid tenon between a post and a rail are verified with the real kernel
- **THEN** `joint_validity` is `PASS` in both, with the message "no joints are modelled" in the first

#### Scenario: VERIFY-013.S2 — Broken joints fail with the rule that broke
- **WHEN** joints are verified whose partner is missing, whose mirror is missing, whose parts are 50 mm apart, whose length is longer than twice the part extent, and whose width exceeds the part's cross-section
- **THEN** each design gets `joint_validity` `FAIL` with the failing joint id in `details.joints` and a different `rule` (`partner_missing`, `mirror_missing`, `not_touching`, `too_long`, `too_wide`), and the verdict is `REPAIR`

### Requirement: VERIFY-017 — fastening requires every touching pair to be joined, with the fastener in the 3D model
Unless blocked by a failing `schema_validity` (VERIFY-006) or `geometry_validity`, the required check `fastening` SHALL be `FAIL` when two parts support each other (overlap, or face contact of at least `min_contact_area_mm2`, the same relation `connectivity` uses) and no joint names one as the other's `with_part`, or when a joint is not in the built model (`BuiltModel.joint_ids`; a joint whose partner is missing is not built). A joint of any kind fastens a pair: `screw`, `dowel` (with or without `glue`), `tenon`, `dovetail`. The `FAIL` SHALL list the offenders in `details.unfastened` (`{a, b}`) and `details.not_in_model` (joint ids), with `part_ids` of the parts involved; otherwise the check is `PASS`. Each joint SHALL be a solid in the built model and, in the GLB, a node named `joint:<id>` coloured by its kind (GEOMETRY-013).

#### Scenario: VERIFY-017.S1 — Touching parts without a joint fail
- **WHEN** a post stands on a rail with no joint between them
- **THEN** `fastening` is `FAIL` and required, `details.unfastened` is `[{a: "P-001", b: "P-002"}]` and the verdict is `REPAIR`

#### Scenario: VERIFY-017.S2 — Every fastener kind satisfies it
- **WHEN** the same pair is joined by a tenon, a dowel, a glued dowel, a screw or a dovetail
- **THEN** `fastening` is `PASS` and the verdict is `PASS` in each

#### Scenario: VERIFY-017.S3 — A joint missing from the model fails
- **WHEN** a part holds a joint whose partner part is absent
- **THEN** `fastening` is `FAIL` with that joint id in `details.not_in_model`

### Requirement: VERIFY-014 — stock_fit warns about parts that do not fit standard stock
The non-required check `stock_fit` SHALL compare the sorted `size_mm` of every part (largest to smallest) with `VerifyConfig.stock_max_length_mm` (2440), `stock_max_width_mm` (1220) and `stock_max_thickness_mm` (100) and be `PASS` when all fit. Otherwise it SHALL be `WARNING` (never `FAIL`: a glue-up or special order is a legitimate answer), with `part_ids` of the offenders and a message that names the first one and the limit it exceeds. It needs no kernel, but is `NOT_EVALUATED` when `schema_validity` fails (VERIFY-006).

#### Scenario: VERIFY-014.S1 — Ordinary parts fit
- **WHEN** parts `1200 × 25 × 600`, `720 × 45 × 45` and a `cylinder 40 × 300 × 40` are checked
- **THEN** `stock_fit` is `PASS`

#### Scenario: VERIFY-014.S2 — An oversized part warns, the verdict is not blocked
- **WHEN** a part `3000 × 25 × 300` and a part `400 × 150 × 150` are checked next to otherwise passing checks
- **THEN** `stock_fit` is `WARNING` with both ids, the message names the 2440 mm limit, and the verdict stays `PASS`

### Requirement: VERIFY-015 — tool_access warns about parts and joints that need more than hand tools
The non-required check `tool_access` SHALL assume a hand saw, plane, chisel, drill and bits up to `VerifyConfig.max_drill_mm` (25) and be `PASS` when nothing needs more. It SHALL be `WARNING` for: a part rotated about any axis by an angle that is not a multiple of 90° (compound or angled cuts), a `cylinder` part (needs turning or shaping), and a `dowel` or `screw` joint whose `width_mm` exceeds the drill limit. `part_ids` SHALL list the parts involved, `details.reasons` one `{id, reason}` per finding with the reasons `angled_cut`, `turned_part` and `drill_too_large`, and the message SHALL state the tool assumption.

#### Scenario: VERIFY-015.S1 — A rectilinear design passes
- **WHEN** boxes rotated by 0° and 90° with a tenon joint are checked
- **THEN** `tool_access` is `PASS` and its message states the hand-tool assumption

#### Scenario: VERIFY-015.S2 — Angled, turned and oversized-bore parts warn
- **WHEN** a box rotated 30°, a cylinder, and a dowel joint of width 30 are checked
- **THEN** `tool_access` is `WARNING`, `details.reasons` holds `angled_cut`, `turned_part` and `drill_too_large`, and the verdict stays `PASS`

### Requirement: VERIFY-016 — external_dimensions evaluates dimension targets
`VerifyConfig.dimension_targets` SHALL be a list of `DimensionTarget` (`axis` in `x`, `y`, `z`; optional `min_mm`, optional `max_mm`; at least one bound) over the overall extent of the design (union of part bounding boxes). With no targets `external_dimensions` is `NOT_EVALUATED` (VERIFY-006). With targets it SHALL be a required check: `PASS` when every target holds, otherwise `FAIL` with `details.misses` listing `{axis, actual_mm, min_mm, max_mm}` and the message naming the first miss; no requirement entity is read or created by this change.

#### Scenario: VERIFY-016.S1 — No targets, nothing claimed
- **WHEN** a design is verified with the default configuration
- **THEN** `external_dimensions` is `NOT_EVALUATED`, non-required, with the reason "no dimension requirements are recorded yet"

#### Scenario: VERIFY-016.S2 — Targets that hold pass
- **WHEN** a design 600 mm wide, 720 mm high and 400 mm deep is verified with targets `y ∈ [700, 760]` and `x ≤ 650`
- **THEN** `external_dimensions` is `PASS` and required

#### Scenario: VERIFY-016.S3 — A missed target demands repair
- **WHEN** the same design is verified with the target `y ≥ 800`
- **THEN** `external_dimensions` is `FAIL` with `details.misses[0].actual_mm` equal to 720 and the verdict is `REPAIR`
