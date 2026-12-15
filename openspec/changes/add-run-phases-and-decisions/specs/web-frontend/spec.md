## MODIFIED Requirements

### Requirement: WEB-FRONTEND-005 — Run view-model reducer
A pure reducer SHALL fold `AgentEvent`s into a Run view-model holding: status, provider and model, steps (id, kind, name, phase, input, output, error, status, duration), assistant text per message id, created revisions, recorded decisions (`decision.recorded`, WEB-FRONTEND-100), per-step `decisionId` and `revisionId`, usage, last processed `seq`, start and finish timestamps. Events whose `seq` is not greater than the last processed one MUST be ignored. Unknown event types (anything the reducer does not list here) MUST be ignored without throwing.

#### Scenario: WEB-FRONTEND-005.S1 — Step lifecycle
- **WHEN** `step.started` and then `step.finished` (status `error`, error "bad input") arrive for the same `step_id`
- **THEN** the step goes from `running` to `error` and carries the output, error text and `duration_ms`

#### Scenario: WEB-FRONTEND-005.S2 — Assistant text assembly
- **WHEN** `assistant.delta` events for one `message_id` arrive, followed by `assistant.message`
- **THEN** the deltas are concatenated in order while streaming, and the final message text replaces them

#### Scenario: WEB-FRONTEND-005.S3 — Duplicates, gaps and unknown types
- **WHEN** an event with an already processed `seq` arrives, or an event of an unknown type, or an event with a gap
- **THEN** the first two leave the state unchanged and the gap sets `needsResync` without applying the event

#### Scenario: WEB-FRONTEND-005.S4 — Run completion
- **WHEN** `run.finished` arrives with status `budget_exceeded` and usage
- **THEN** the view-model status is `budget_exceeded`, usage is stored and the finish timestamp is set

## ADDED Requirements

### Requirement: WEB-FRONTEND-100 — The run view-model keeps phases, decisions and revision links
The run reducer SHALL store, per step, `phase`, `decisionId` and `revisionId` (null when the event lacks them), and a map of recorded decisions (`decision.recorded`: id, text) on the run view. Folding the same stored events twice MUST give identical views (replay needs no agent), and events without the new fields (old runs) MUST fold without error.

#### Scenario: WEB-FRONTEND-100.S1 — Decision and revision links are folded
- **WHEN** `decision.recorded`, `step.started` (phase `design`, that `decision_id`) and `step.finished` (with `revision_id`) arrive
- **THEN** the view holds the decision text by id and the step carries `phase: design`, the `decisionId` and the `revisionId`

#### Scenario: WEB-FRONTEND-100.S2 — Old runs fold unchanged
- **WHEN** the stored events of a run without `decision_id`, `revision_id` and decisions are folded
- **THEN** every step has `decisionId` and `revisionId` null, the decision map is empty and nothing throws

#### Scenario: WEB-FRONTEND-100.S3 — Replay is deterministic
- **WHEN** the stored events of a run with phases and decisions are folded twice
- **THEN** both views are deeply equal and the steps group into the same phases in the same order

### Requirement: WEB-FRONTEND-101 — The run card groups steps by their recorded phase
The run card SHALL group consecutive steps by `step.phase` and label each group with the phase name from the i18n catalogue (Understand, Plan, Design, Verify, Diagnose, Redesign, Verify again). A step without a phase (old runs) MUST fall back to `verify` for a `check` step and `design` for anything else.

#### Scenario: WEB-FRONTEND-101.S1 — Phase groups in order
- **WHEN** a run's steps have phases `understand`, `design`, `design`, `verify`, `diagnose`, `redesign`, `verify_again`
- **THEN** the card shows six groups headed Understand, Design, Verify, Diagnose, Redesign and Verify again, in that order

#### Scenario: WEB-FRONTEND-101.S2 — Phase-less steps fall back
- **WHEN** a run's steps all have `phase: null`, one of them a check
- **THEN** the card shows a Design group and a Verify group, as before
