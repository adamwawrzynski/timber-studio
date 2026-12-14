## ADDED Requirements

### Requirement: BACKEND-API-020 — Event store guards unknown runs
`Store.append_event` for a run id that does not exist SHALL raise `KeyError` and store nothing. `Store.list_events` for an
unknown run id SHALL return an empty list.

#### Scenario: BACKEND-API-020.S1 — Append to an unknown run
- **WHEN** an event is appended for a run id that was never created
- **THEN** `KeyError` is raised and no event row exists

#### Scenario: BACKEND-API-020.S2 — List events of an unknown run
- **WHEN** events are listed for an unknown run id
- **THEN** the result is an empty list

### Requirement: BACKEND-API-021 — Tolerant Last-Event-ID
A `Last-Event-ID` header that is not a non-negative integer SHALL be ignored, so the stream replays from the first event
(the same as having no header); it SHALL NOT produce an error response.

#### Scenario: BACKEND-API-021.S1 — Non-numeric header
- **WHEN** a finished run's events are requested with `Last-Event-ID: abc`
- **THEN** the response is 200 and replays every event from seq 1

### Requirement: BACKEND-API-022 — Cancel and termination edges
Cancelling a run that the database lists as `running` but that has no cancel flag in this process SHALL answer 200 and change
nothing. If the runner task is cancelled by something other than the backend's cancel flag, the run SHALL end `cancelled`
with no `error`. `RunManager.ensure_finished` for an unknown run id SHALL do nothing.

#### Scenario: BACKEND-API-022.S1 — Running in the database but not in this process
- **WHEN** a run row with status `running` exists that was not started by this process and its cancel endpoint is called
- **THEN** the response is 200, no `run.finished` is appended and the run stays `running`

#### Scenario: BACKEND-API-022.S2 — Runner cancelled from outside
- **WHEN** the runner raises `asyncio.CancelledError` without the cancel flag having been set
- **THEN** the run ends with `run.finished(cancelled)` and `error` null

#### Scenario: BACKEND-API-022.S3 — ensure_finished on an unknown run
- **WHEN** `ensure_finished` is called with a run id that does not exist
- **THEN** it returns without raising and without creating any event

### Requirement: BACKEND-API-023 — Store rejects an unknown project
`Store.allocate_part_id` and `Store.create_revision` for a project id that does not exist SHALL raise `KeyError` with the
project id, and SHALL NOT change any row (no orphan revision, no counter update).

#### Scenario: BACKEND-API-023.S1 — Revision for an unknown project
- **WHEN** `create_revision` is called with an unknown project id
- **THEN** `KeyError` is raised and no revision row exists

#### Scenario: BACKEND-API-023.S2 — Part id for an unknown project
- **WHEN** `allocate_part_id` is called with an unknown project id
- **THEN** `KeyError` is raised
