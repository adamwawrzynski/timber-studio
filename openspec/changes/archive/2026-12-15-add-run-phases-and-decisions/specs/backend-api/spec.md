## MODIFIED Requirements

### Requirement: BACKEND-API-001 — Domain schemas validate project data and agent events
The system SHALL define Pydantic schemas `Part`, `Revision`, `Project`, `Message` and `AgentEvent` in `src/domain/` exactly as specified in `docs/design/event-contract.md`. `Part` SHALL accept only `kind = "box"`, positive `size_mm` of exactly three numbers, three-number `position_mm` and `rotation_deg` (default `[0, 0, 0]`), and a `#rrggbb` colour. `AgentEvent.payload` SHALL be validated against a typed payload model selected by `AgentEvent.type`; only the eight contract types (`run.started`, `assistant.delta`, `assistant.message`, `step.started`, `step.finished`, `revision.created`, `decision.recorded`, `run.finished`) SHALL be accepted.

#### Scenario: BACKEND-API-001.S1 — Valid part is accepted with defaults
- **WHEN** a `Part` is built from `id`, `name`, `kind="box"`, `size_mm`, `position_mm`, `material` and `color` without `rotation_deg`
- **THEN** validation succeeds and `rotation_deg` equals `[0, 0, 0]`

#### Scenario: BACKEND-API-001.S2 — Invalid part is rejected
- **WHEN** a `Part` is built with a non-positive size, a `size_mm` of length other than 3, a colour not matching `#rrggbb`, or `kind` other than `"box"`
- **THEN** validation fails with a validation error

#### Scenario: BACKEND-API-001.S3 — Event payload is validated per type
- **WHEN** an `AgentEvent` of type `run.finished` is built with a payload holding `status`, `error` and `usage` (`input_tokens`, `output_tokens`, `iterations`, `tool_calls`)
- **THEN** validation succeeds and the payload is exposed as the matching typed model

#### Scenario: BACKEND-API-001.S4 — Unknown type or malformed payload is rejected
- **WHEN** an `AgentEvent` is built with a type outside the eight contract types, or with a payload missing a required field for its type (for example `step.finished` without `step_id`) or holding an invalid enum value (for example `status="done"`)
- **THEN** validation fails with a validation error

## ADDED Requirements

### Requirement: BACKEND-API-100 — The event schema carries phase, decision and revision links
`phase` on `step.started` is optional on read (stored events written before this change carry `null`). `step.started` SHALL accept `phase` (one of `understand`, `plan`, `design`, `verify`, `diagnose`, `redesign`, `verify_again`, or null) and an optional `decision_id`; `step.finished` SHALL accept an optional `revision_id`; the event type `decision.recorded { decision_id, text }` SHALL be valid, persisted and replayed like every other event. An unknown phase name MUST be rejected. Events stored before this change (no `decision_id`, no `revision_id`, no `decision.recorded`) MUST still validate and be returned unchanged by the run and SSE endpoints.

#### Scenario: BACKEND-API-100.S1 — New fields validate
- **WHEN** a `step.started` with phase `diagnose` and `decision_id` `dec-1`, a `step.finished` with `revision_id`, and a `decision.recorded` are validated
- **THEN** all three validate, and a `step.started` with phase `daydream` is rejected

#### Scenario: BACKEND-API-100.S2 — Old stored events still load
- **WHEN** a run whose stored `step.started` has `phase: null` and no `decision_id`, and whose `step.finished` has no `revision_id`, is read through `GET /runs/{id}`
- **THEN** the events are returned with those fields absent or null and nothing fails

#### Scenario: BACKEND-API-100.S3 — Decision events replay in order
- **WHEN** a run that recorded a `decision.recorded` is replayed over SSE
- **THEN** the decision arrives between the surrounding events in the stored order with a gap-free `seq`
