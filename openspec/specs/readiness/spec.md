# readiness Specification

## Purpose
TBD - created by archiving change add-readiness-gate. Update Purpose after archive.
## Requirements
### Requirement: READINESS-001 — assess_readiness reports what is missing before design starts
The tool `assess_readiness` (`furniture_type` optional non-blank string, `overall_size_mm` optional `[x, y, z]` of positive numbers, `missing` list of at most 10 non-blank strings, default empty) SHALL return `{"ready": bool, "missing": [str]}`. `missing` SHALL start with the harness items, in this order: `"furniture_type"` when no furniture type was given and `"overall_size_mm"` when no dimensions were given, followed by the agent's own entries; `ready` SHALL be true exactly when `missing` is empty, except for a skipped run (READINESS-003), where the result is always ready and carries an extra key `assumed`. The harness items SHALL NOT depend on what the agent put in `missing`. The tool's `Tool.phase` hint SHALL be `understand` (AGENT-LOOP-100), and the result of the run's latest call SHALL be remembered for the run.

#### Scenario: READINESS-001.S1 — Dimensions missing means not ready whatever the agent says
- **WHEN** `assess_readiness` is called with `furniture_type` "table", no `overall_size_mm` and an empty `missing`
- **THEN** it returns `ready` false and `missing == ["overall_size_mm"]`

#### Scenario: READINESS-001.S2 — Everything known means ready
- **WHEN** it is called with `furniture_type` "table", `overall_size_mm` `[1200, 740, 600]` and an empty `missing`
- **THEN** it returns `ready` true and `missing == []`

#### Scenario: READINESS-001.S3 — The agent's own gaps are kept after the harness items
- **WHEN** it is called with a type, dimensions and `missing` `["wood species"]`; and with no type, no dimensions and `missing` `["wood species"]`
- **THEN** the first returns `ready` false with `["wood species"]`, the second `["furniture_type", "overall_size_mm", "wood species"]`

### Requirement: READINESS-002 — Planning and editing are refused until the run is ready
The harness SHALL refuse `set_plan` and every tool in `MUTATING_TOOLS` except `add_requirement`, `update_requirement` and `set_reference_interpretation` with an error starting `readiness_required` (a failed step, no revision) unless the run's latest `assess_readiness` result is `ready` or the run was skipped (READINESS-003). A later assessment that is not ready SHALL block again. Read-only tools, `get_plan`, `ask_user` and `assess_readiness` SHALL never be refused by this gate. The gate SHALL be the outermost guard of those tools: it SHALL run before every other check they have (the project's own plan requirement, if any, and the approval check of SETTINGS-005).

#### Scenario: READINESS-002.S1 — An edit without an assessment is refused
- **WHEN** a run calls `add_part` before any `assess_readiness`
- **THEN** the step ends `error` starting with `readiness_required`, and no revision exists

#### Scenario: READINESS-002.S2 — A ready assessment opens the gate
- **WHEN** a run calls `assess_readiness` with type and dimensions, then `set_plan`, then `add_part`
- **THEN** the plan is saved and the part is added

#### Scenario: READINESS-002.S3 — Not ready blocks planning but not reading or asking
- **WHEN** the latest assessment is not ready and the run calls `set_plan`, `get_plan` and `get_requirements`
- **THEN** `set_plan` ends `error` with `readiness_required` while `get_plan` and `get_requirements` succeed

#### Scenario: READINESS-002.S4 — A later not-ready assessment blocks again
- **WHEN** a ready assessment is followed by one without dimensions and then `add_part`
- **THEN** `add_part` ends `error` with `readiness_required`

### Requirement: READINESS-003 — The user can skip the questions for one run
The `QuestionBroker` SHALL treat the answer text `__skip__` as a skip: it SHALL be delivered like any answer, and in addition mark that run as skipped. `ask_user` SHALL return `{"answer": "skipped", "instruction": "<text>"}` for it, where the instruction tells the agent to propose a design now and to record every assumption with `add_requirement` source `inferred`. For a skipped run the gate of READINESS-002 SHALL pass and `assess_readiness` SHALL return `ready` true with the unresolved items in an extra key `assumed`. The skip SHALL apply to that run only.

#### Scenario: READINESS-003.S1 — A skip answer unblocks editing
- **WHEN** a run is blocked by READINESS-002, calls `ask_user`, receives the answer `__skip__`, and then calls `add_part`
- **THEN** the step of `ask_user` finishes `ok` with `output.answer == "skipped"` and an `instruction`, and `add_part` succeeds

#### Scenario: READINESS-003.S2 — After a skip the assessment lists what was assumed
- **WHEN** a skipped run calls `assess_readiness` with no dimensions and `missing` `["wood species"]`
- **THEN** it returns `ready` true, `missing == []` and `assumed == ["overall_size_mm", "wood species"]`

#### Scenario: READINESS-003.S3 — The skip does not carry over to the next run
- **WHEN** a second run starts after the first was skipped and calls `add_part`
- **THEN** it ends `error` with `readiness_required`

### Requirement: READINESS-004 — A question can carry a preview that never changes the model
`ask_user` SHALL accept an optional `preview`: a list of at most 20 `NewPart` (the model used by `add_part`), validated like `add_part`. The preview SHALL be part of the step `input` so a client can draw it, and SHALL NOT create parts, a revision or a `revision.created` event. An invalid preview SHALL end the step `error` at validation without waiting for an answer.

#### Scenario: READINESS-004.S1 — The preview is in the step input and changes nothing
- **WHEN** a run calls `ask_user` with a question and a preview of two parts, and the answer arrives
- **THEN** `step.started` carries the preview in `input`, and the project has no revision and no parts afterwards

#### Scenario: READINESS-004.S2 — An invalid preview fails the step
- **WHEN** `ask_user` is called with a preview part whose `size_mm` has a zero
- **THEN** the step ends `error` and the run is not waiting for an answer

### Requirement: READINESS-005 — The default composition registers the gate and the tool
`create_default_app()` SHALL register `assess_readiness`, wrap the tools with the readiness gate as the outermost guard, and share the `QuestionBroker` with it so a skip answer reaches the gate; the tool spec of `assess_readiness` SHALL be given to the provider. The default app's scripted provider is `ScriptedProvider.plant_stand(planned=True)` (the variant that also uses the plan tools), and that script SHALL call `assess_readiness` (with type and dimensions) before its first `set_plan`, so AGENT-LOOP-011.S1 keeps passing.

#### Scenario: READINESS-005.S1 — The default app enforces the gate
- **WHEN** the default app is created and a provider whose first action is `add_part` is plugged in, and a run is started
- **THEN** the provider received a spec for `assess_readiness`, and the `add_part` step ends `error` starting with `readiness_required`

#### Scenario: READINESS-005.S2 — The scripted default run passes through the gate
- **WHEN** a run on the default app with `TIMBER_PROVIDER=scripted` completes
- **THEN** its first tool step is an `ok` `assess_readiness`, it comes before the first `set_plan`, and the run ends `completed` with at least one `revision.created`
