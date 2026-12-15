## MODIFIED Requirements

### Requirement: AGENT-LOOP-002 — Tool step pairing
For every tool call the loop starts (a call that is never started because of a budget stop or cancellation emits no step events), the loop SHALL emit `step.started` (kind `tool`, tool name, tool input, `phase` per AGENT-LOOP-100, `decision_id` per AGENT-LOOP-101, a `step_id` unique
within the run) followed by exactly one `step.finished` with the same `step_id`, a `status` of `ok` or `error`, the tool output,
`duration_ms` and `revision_id` (AGENT-LOOP-102). Tool results SHALL be returned to the provider as observations on the next turn, correlated by the provider's tool call id.

#### Scenario: AGENT-LOOP-002.S1 — Successful tool call is bracketed by started and finished
- **WHEN** the provider requests `get_project_summary` and the tool succeeds
- **THEN** `step.started` and `step.finished(status="ok")` with the same `step_id` are emitted consecutively, with `duration_ms` >= 0 and the tool result as `output`; the `phase` is one of the AGENT-LOOP-100 phases

#### Scenario: AGENT-LOOP-002.S2 — Observation reaches the next provider turn
- **WHEN** a tool call completes and the loop calls the provider again
- **THEN** the messages passed to the provider contain a tool result whose id equals the requested tool call id and whose content equals the step output

## ADDED Requirements

### Requirement: AGENT-LOOP-100 — Steps carry the loop phase
The loop SHALL set `step.started.phase` from its own state: before any repair round a tool step is `understand` or `verify` when its `Tool.phase` hint says so and `design` otherwise, and the completion-gate step (kind `check`; it does not count toward `tool_calls` or the tool budget) is `verify`; in a repair round (after the gate returned REPAIR) a tool step is `diagnose` (hint `understand`), `verify_again` (hint `verify`) or `redesign` (no hint), and the next gate step is `verify_again`. The phase MUST NOT depend on model output.

#### Scenario: AGENT-LOOP-100.S1 — Phases before a repair round
- **WHEN** a run calls `get_project_summary` (hint `understand`), then `add_part`, and the gate runs
- **THEN** the three `step.started` events have phase `understand`, `design` and `verify`

#### Scenario: AGENT-LOOP-100.S2 — Phases in a repair round
- **WHEN** the gate returns REPAIR, then the model calls `get_project_summary`, `add_part`, and the gate runs again
- **THEN** those steps have phase `diagnose`, `redesign` and `verify_again`

### Requirement: AGENT-LOOP-101 — The agent's reason for a tool call is recorded
When a model turn has non-empty text and at least one tool call, the loop SHALL emit one `decision.recorded { decision_id, text }` (ids `dec-<n>`, deterministic per run, `text` = the turn's text) before the first `step.started` of that turn, and every tool step of that turn SHALL carry that `decision_id`. A turn without text, and the gate step, SHALL have `decision_id: null` and emit no decision.

#### Scenario: AGENT-LOOP-101.S1 — Decision precedes its steps
- **WHEN** a turn says "I'll add a base" and calls `add_part` twice
- **THEN** one `decision.recorded` with that text is emitted before the first `step.started`, and both steps carry its `decision_id`

#### Scenario: AGENT-LOOP-101.S2 — No text, no decision
- **WHEN** a turn calls a tool with empty text, and later the gate runs
- **THEN** no `decision.recorded` is emitted and the tool step and the gate step have `decision_id: null`

### Requirement: AGENT-LOOP-102 — Steps link the revision they created or checked
`step.finished.revision_id` SHALL be the id of the revision a mutating tool step created (equal to the `revision_id` of the `revision.created` that follows), and the id of the current revision for a gate step; it MUST be `null` for a step that neither created nor checked a revision.

#### Scenario: AGENT-LOOP-102.S1 — Mutating step links its revision
- **WHEN** `add_part` succeeds and creates revision 1
- **THEN** its `step.finished.revision_id` equals the `revision_id` of the following `revision.created`

#### Scenario: AGENT-LOOP-102.S2 — Gate step links the checked revision, read-only step none
- **WHEN** a read-only tool step finishes, and then the gate step finishes with revision 1 current
- **THEN** the read-only step has `revision_id: null` and the gate step has revision 1's id
