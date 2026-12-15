## MODIFIED Requirements

### Requirement: BACKEND-API-001 — Domain schemas validate project data and agent events
The system SHALL define Pydantic schemas `Part`, `Revision`, `Project`, `Message` and `AgentEvent` in `src/domain/` exactly as specified in `docs/design/event-contract.md`. `Part` SHALL accept only `kind` in `box`, `cylinder` and `tapered_leg`, positive `size_mm` of exactly three numbers, three-number `position_mm` and `rotation_deg` (default `[0, 0, 0]`), a `#rrggbb` colour, `taper_ratio` (default `1`, between `0.1` and `1`, different from `1` only for `tapered_leg`), a `cylinder` whose `size_mm` x and z are equal, and `joints` (a list of `Joint`, default empty). `AgentEvent.payload` SHALL be validated against a typed payload model selected by `AgentEvent.type`; only the seven contract types (`run.started`, `assistant.delta`, `assistant.message`, `step.started`, `step.finished`, `revision.created`, `run.finished`) SHALL be accepted.

#### Scenario: BACKEND-API-001.S1 — Valid part is accepted with defaults
- **WHEN** a `Part` is built from `id`, `name`, `kind="box"`, `size_mm`, `position_mm`, `material` and `color` without `rotation_deg`
- **THEN** validation succeeds and `rotation_deg` equals `[0, 0, 0]`

#### Scenario: BACKEND-API-001.S2 — Invalid part is rejected
- **WHEN** a `Part` is built with a non-positive size, a `size_mm` of length other than 3, a colour not matching `#rrggbb`, or `kind` other than `box`, `cylinder` or `tapered_leg`
- **THEN** validation fails with a validation error

#### Scenario: BACKEND-API-001.S3 — Event payload is validated per type
- **WHEN** an `AgentEvent` of type `run.finished` is built with a payload holding `status`, `error` and `usage` (`input_tokens`, `output_tokens`, `iterations`, `tool_calls`)
- **THEN** validation succeeds and the payload is exposed as the matching typed model

#### Scenario: BACKEND-API-001.S4 — Unknown type or malformed payload is rejected
- **WHEN** an `AgentEvent` is built with a type outside the seven contract types, or with a payload missing a required field for its type (for example `step.finished` without `step_id`) or holding an invalid enum value (for example `status="done"`)
- **THEN** validation fails with a validation error

#### Scenario: BACKEND-API-001.S5 — Kinds, taper and joints validate
- **WHEN** a `cylinder` with `size_mm [40, 300, 40]`, a `tapered_leg` with `taper_ratio 0.6` and a box with a `Joint` are built, and then a cylinder with `size_mm [40, 300, 30]`, a box with `taper_ratio 0.6`, a `tapered_leg` with `taper_ratio 0.05` and a joint with `width_mm 0`
- **THEN** the first three validate and the other four fail with a validation error

## ADDED Requirements

### Requirement: BACKEND-API-045 — A waiting question is answered over HTTP
`POST /api/runs/{run_id}/answer` with `{"answer": "<non-blank text, at most 2000 characters>"}` SHALL deliver the text to the question the run is waiting on (`ask_user`) and answer 202. An unknown run SHALL answer 404 and a run that is not waiting for an answer 409; a blank or longer answer SHALL answer 422. The endpoint SHALL exist only when the app was composed with a question broker; the stored events SHALL contain the answer only as the output of the `ask_user` step.

#### Scenario: BACKEND-API-045.S1 — The answer reaches the waiting question
- **WHEN** a run waits on a question and the answer "oak" is posted
- **THEN** the answer is 202 and the waiting call returns "oak"

#### Scenario: BACKEND-API-045.S2 — Nothing waits, unknown run, bad body
- **WHEN** an answer is posted to a run that waits for nothing, to an unknown run id, and with a blank answer
- **THEN** the answers are 409, 404 and 422
