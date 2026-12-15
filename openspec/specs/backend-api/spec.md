# backend-api Specification

## Purpose
TBD - created by archiving change add-backend-api. Update Purpose after archive.
## Requirements
### Requirement: BACKEND-API-001 — Domain schemas validate project data and agent events
The system SHALL define Pydantic schemas `Part`, `Revision`, `Project`, `Message` and `AgentEvent` in `src/domain/` exactly as specified in `docs/design/event-contract.md`. `Part` SHALL accept only `kind` in `box`, `cylinder` and `tapered_leg`, positive `size_mm` of exactly three numbers, three-number `position_mm` and `rotation_deg` (default `[0, 0, 0]`), a `#rrggbb` colour, `taper_ratio` (default `1`, between `0.1` and `1`, different from `1` only for `tapered_leg`), a `cylinder` whose `size_mm` x and z are equal, and `joints` (a list of `Joint`, default empty). `AgentEvent.payload` SHALL be validated against a typed payload model selected by `AgentEvent.type`; only the eight contract types (`run.started`, `assistant.delta`, `assistant.message`, `step.started`, `step.finished`, `revision.created`, `decision.recorded`, `run.finished`) SHALL be accepted.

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
- **WHEN** an `AgentEvent` is built with a type outside the eight contract types, or with a payload missing a required field for its type (for example `step.finished` without `step_id`) or holding an invalid enum value (for example `status="done"`)
- **THEN** validation fails with a validation error

#### Scenario: BACKEND-API-001.S5 — Kinds, taper and joints validate
- **WHEN** a `cylinder` with `size_mm [40, 300, 40]`, a `tapered_leg` with `taper_ratio 0.6` and a box with a `Joint` are built, and then a cylinder with `size_mm [40, 300, 30]`, a box with `taper_ratio 0.6`, a `tapered_leg` with `taper_ratio 0.05` and a joint with `width_mm 0`
- **THEN** the first three validate and the other four fail with a validation error

### Requirement: BACKEND-API-002 — Events are persisted in an append-only log with gap-free sequence numbers
The store SHALL persist every `AgentEvent` in an append-only table keyed by `(run_id, seq)`. `seq` SHALL start at 1 for each run and increase by exactly 1 per appended event, independently per run. The store SHALL validate an event (BACKEND-API-001) before storing it, and an invalid event SHALL NOT be stored and SHALL NOT consume a `seq`. Appending `run.finished` SHALL set the run's status to the finish status in the same transaction, and appending any event to a run that already has a `run.finished` event SHALL be rejected. The store SHALL list a run's events in `seq` order, optionally only those with `seq` greater than a given value.

#### Scenario: BACKEND-API-002.S1 — Sequence numbers are gap-free per run
- **WHEN** three events are appended to run A, one to run B, then two more to run A
- **THEN** run A holds `seq` 1 to 5 in append order and run B holds `seq` 1

#### Scenario: BACKEND-API-002.S2 — Listing after a sequence number
- **WHEN** events 1 to 5 exist for a run and events are listed with `after=3`
- **THEN** only the events with `seq` 4 and 5 are returned, in order; `after=5` returns an empty list

#### Scenario: BACKEND-API-002.S3 — Events survive reopening the database
- **WHEN** events are appended to a file-backed store, the store is closed and a new store is opened on the same file
- **THEN** the same events are listed with identical `seq`, `type`, `ts` and payloads

#### Scenario: BACKEND-API-002.S4 — Invalid event is not stored
- **WHEN** an event with a malformed payload is appended, then a valid event is appended
- **THEN** the first append raises a validation error and the valid event is stored with the next `seq` (no gap)

#### Scenario: BACKEND-API-002.S5 — run.finished closes the run
- **WHEN** `run.finished` with `status="completed"` is appended
- **THEN** the run's status becomes `completed` and a further append to that run raises an error without storing anything

### Requirement: BACKEND-API-003 — Projects, messages and revisions are persisted
The store SHALL persist projects, chat messages and revisions. Messages SHALL be listed oldest first; a user message created for a run SHALL carry that run's id. The store SHALL list a project's runs oldest first as `{run_id, status, created_at}`. Revision numbers SHALL be 1-based, gap-free and unique per project, the current revision SHALL be the highest-numbered one, and a stored revision (with its parts snapshot) SHALL NOT change when later revisions are created. Part ids SHALL be allocated by the store per project as `P-001`, `P-002`, … and SHALL NOT be reused, including after a part has been removed from later revisions.

#### Scenario: BACKEND-API-003.S1 — Project round trip
- **WHEN** a project is created with a name and then fetched by id, and a different id is fetched
- **THEN** the first fetch returns the project with an opaque id, the name and a `created_at`, and the second returns nothing

#### Scenario: BACKEND-API-003.S2 — Messages are listed oldest first
- **WHEN** a user message and then an assistant message (with a `run_id`) are added to a project
- **THEN** listing returns them in insertion order with their roles, text and `run_id`

#### Scenario: BACKEND-API-003.S6 — Runs are listed oldest first with their status
- **WHEN** two runs are created in a project (the first finished with `completed`, the second still running) and one run in another project
- **THEN** listing the project's runs returns the first then the second, each with `run_id`, its status (`completed`, `running`) and `created_at`, and nothing from the other project

#### Scenario: BACKEND-API-003.S3 — Revision numbers per project
- **WHEN** two revisions are created in project A and one in project B
- **THEN** A's revisions are numbered 1 and 2 (current revision 2) and B's revision is numbered 1

#### Scenario: BACKEND-API-003.S4 — Part ids are never reused
- **WHEN** three part ids are allocated, a later revision omits the second part, and another id is requested
- **THEN** the ids are `P-001`, `P-002`, `P-003` and the next one is `P-004`

#### Scenario: BACKEND-API-003.S5 — Stored revisions are immutable snapshots
- **WHEN** revision 1 holds one part and revision 2 holds two parts
- **THEN** fetching revision 1 still returns exactly its one part

### Requirement: BACKEND-API-004 — Health and configuration endpoints
`GET /api/health` SHALL return `{"status": "ok"}`. `GET /api/config` SHALL return an object that contains at least `{"provider", "has_key"}` taken from the app settings (the remaining keys are defined by SETTINGS-004): `has_key` SHALL be true for the `scripted` provider, and for `anthropic` SHALL be true only when an API key is configured. The response SHALL NOT contain the key or any part of it.

#### Scenario: BACKEND-API-004.S1 — Health check
- **WHEN** a client requests `GET /api/health`
- **THEN** the response is 200 with `{"status": "ok"}`

#### Scenario: BACKEND-API-004.S2 — Scripted provider config
- **WHEN** the app is configured with provider `scripted` and a client requests `GET /api/config`
- **THEN** the response contains `"provider": "scripted"` and `"has_key": true`

#### Scenario: BACKEND-API-004.S3 — Anthropic without a key
- **WHEN** the app is configured with provider `anthropic` and no key
- **THEN** `GET /api/config` contains `"provider": "anthropic"` and `"has_key": false`

#### Scenario: BACKEND-API-004.S4 — Anthropic with a key never leaks it
- **WHEN** the app is configured with provider `anthropic` and the key `sk-test-secret`
- **THEN** `GET /api/config` returns `has_key: true` and the response body does not contain `sk-test-secret`

### Requirement: BACKEND-API-005 — Project endpoints
The API SHALL provide `POST /api/projects`, `GET /api/projects/{id}`, `GET /api/projects/{id}/messages`, `GET /api/projects/{id}/revisions` and `GET /api/projects/{id}/revisions/{number}` with the shapes defined in `docs/design/event-contract.md`. An unknown project or revision number SHALL yield 404 with a `{"detail": ...}` body; a missing or blank project name SHALL yield 422.

#### Scenario: BACKEND-API-005.S1 — Create a project
- **WHEN** a client sends `POST /api/projects` with `{"name": "Plant stand"}`
- **THEN** the response is 201 with a `Project` holding an id, the name and `created_at`

#### Scenario: BACKEND-API-005.S2 — Blank name is rejected
- **WHEN** a client sends `POST /api/projects` with a missing, empty or whitespace-only name
- **THEN** the response is 422 and no project is created

#### Scenario: BACKEND-API-005.S3 — Get a project with and without revisions
- **WHEN** a client requests a project that has no revisions, and then one that has revisions
- **THEN** `current_revision` is `null` for the first and the highest-numbered `Revision` including its parts for the second

#### Scenario: BACKEND-API-005.S4 — Unknown project returns 404
- **WHEN** a client requests `GET` on `/api/projects/{id}`, its `/messages` and its `/revisions` for an id that does not exist
- **THEN** each response is 404 with a `detail` message

#### Scenario: BACKEND-API-005.S5 — Revision listing and fetch
- **WHEN** a project has two revisions and a client requests `/revisions`, `/revisions/1` and `/revisions/9`
- **THEN** the list holds both revisions with `parts_count` and without `parts`, `/revisions/1` returns the full `Revision` with its parts, and `/revisions/9` is 404

#### Scenario: BACKEND-API-005.S6 — Messages oldest first
- **WHEN** a project has a user and an assistant message and a client requests `/messages`
- **THEN** the list contains both, oldest first

### Requirement: BACKEND-API-006 — Starting a run
`POST /api/projects/{id}/runs` with `{"message": str}` SHALL store the user message (with the new run's id as its `run_id`), create a run in status `running` and start it in the background, then respond 202 with `{"run_id"}` without waiting for the run to finish. An unknown project SHALL yield 404, a missing or blank message 422, and a project that already has a `running` run SHALL yield 409 without storing the message or creating a run.

#### Scenario: BACKEND-API-006.S1 — Run is accepted and the message stored first
- **WHEN** a client posts a message to an existing project whose agent runner blocks
- **THEN** the response is 202 with a `run_id`, the user message is already listed in the project's messages, and `GET /api/runs/{run_id}` reports `running`

#### Scenario: BACKEND-API-006.S6 — The stored user message carries the run id
- **WHEN** a client posts a message and receives `run_id`
- **THEN** the stored user message listed by `/messages` has `role="user"`, the posted text and `run_id` equal to the returned `run_id`

#### Scenario: BACKEND-API-006.S2 — Unknown project
- **WHEN** a client posts a run to a project id that does not exist
- **THEN** the response is 404 and no run is created

#### Scenario: BACKEND-API-006.S3 — Blank message is rejected
- **WHEN** a client posts a run with a missing, empty or whitespace-only message
- **THEN** the response is 422 and no message or run is stored

#### Scenario: BACKEND-API-006.S4 — Second concurrent run is refused
- **WHEN** a client posts a second run to a project whose first run is still `running`
- **THEN** the response is 409, and neither a second user message nor a second run is stored

#### Scenario: BACKEND-API-006.S5 — A finished run frees the project
- **WHEN** the first run of a project has finished and a client posts another message
- **THEN** the response is 202 with a new `run_id`

### Requirement: BACKEND-API-007 — Background run execution persists then publishes events
The backend SHALL run the agent through an injected runner callable passed to `create_app` (`AgentRunner`), invoked once per run with a context holding `run_id`, `project_id`, `user_message`, an `emit(event_type, payload)` callback, a `cancelled()` predicate and a `project` handle (`ProjectHandle`) exposing exactly `current_revision()`, `allocate_part_id()` and `commit_revision(summary, parts)`; the handle is bound to the run, so every committed revision carries the run's `run_id`. The backend SHALL itself append `run.started` (with `user_message_id`, the configured provider and model) as the first event before invoking the runner. Every event passed to `emit` SHALL first be persisted in the event store and only then be published to live subscribers. An `assistant.message` event SHALL additionally persist an assistant `Message` carrying the run's id. The runner is expected to emit every other event type itself, including the final `run.finished`.

#### Scenario: BACKEND-API-007.S1 — run.started comes first
- **WHEN** a run is started with a runner that emits one `assistant.message` and `run.finished`
- **THEN** the stored events are `run.started`, `assistant.message`, `run.finished` with `seq` 1, 2, 3, and `run.started` carries the user message id, the configured provider and model

#### Scenario: BACKEND-API-007.S2 — Persisted before published
- **WHEN** a subscriber is registered for a run and the runner emits an event
- **THEN** at the moment the subscriber receives the event, the same event (same `seq`) is already returned by the event store

#### Scenario: BACKEND-API-007.S3 — Assistant message is stored in the chat
- **WHEN** the runner emits `assistant.message` with `text="Done"`
- **THEN** `GET /api/projects/{id}/messages` lists an assistant message `Done` whose `run_id` is the run's id

#### Scenario: BACKEND-API-007.S4 — Invalid emitted event does not break the run
- **WHEN** the runner emits an event with an unknown type or malformed payload
- **THEN** `emit` raises a validation error to the runner, nothing is stored for it and the log stays gap-free

### Requirement: BACKEND-API-008 — Every run ends with exactly one run.finished and no dangling step
The backend SHALL ensure that each run's event log ends with exactly one `run.finished` and that every `step.started` has a `step.finished` with the same `step_id`, regardless of how the runner behaves. The backend appends `run.finished` or closes steps ONLY IF no `run.finished` is stored yet for the run: the runner owns the terminal event in the normal path (including when its task is cancelled), and the backend SHALL never attempt to append after a stored `run.finished`. If the runner raises, the backend SHALL append `run.finished` with `status="failed"` and `error` set to the exception class name only; the exception message SHALL NOT be stored in any event. If the runner returns without `run.finished`, the backend SHALL append `run.finished` with `status="failed"` and an error saying the agent ended without finishing. If no runner is configured, the run SHALL fail the same way with an error saying so. Before appending a backend-generated `run.finished`, the backend SHALL append `step.finished` with `status="error"` for every step still open, using `output` `{}`, `error` `"closed by backend"` and `duration_ms` measured from that step's `step.started`; a backend-generated `run.finished` carries `usage` of `{input_tokens: 0, output_tokens: 0, iterations: 0, tool_calls: <number of step.started events>}` (the backend does not know model usage when the runner crashed), and the generated events SHALL pass the same payload validation as any other event. On startup the backend SHALL close every run left in `running` by a previous process in the same manner, with an error saying it was interrupted by a server restart.

#### Scenario: BACKEND-API-008.S1 — Runner raises
- **WHEN** the runner raises `RuntimeError("boom")` after emitting nothing
- **THEN** the log is `run.started`, `run.finished` with `status="failed"` and `error == "RuntimeError"`, the text `boom` appears in no stored event, the project accepts a new run, and no exception reaches the HTTP client

#### Scenario: BACKEND-API-008.S2 — Runner returns without finishing
- **WHEN** the runner returns after emitting only `assistant.message`
- **THEN** the backend appends `run.finished` with `status="failed"` and an error saying the agent ended without finishing

#### Scenario: BACKEND-API-008.S3 — Open steps are closed
- **WHEN** the runner emits `step.started` for `step_id="s1"` and then raises
- **THEN** a `step.finished` for `s1` with `status="error"` is stored before the backend's `run.finished`

#### Scenario: BACKEND-API-008.S4 — No runner configured
- **WHEN** the app is created without a runner and a run is started
- **THEN** the run ends `failed` with an error saying no agent runner is configured

#### Scenario: BACKEND-API-008.S5 — Interrupted runs are closed on startup
- **WHEN** the database holds a run in `running` with an open step and a new app is created on it
- **THEN** that run receives `step.finished` (error) and `run.finished` (`failed`, error mentioning the restart), and its project accepts a new run

#### Scenario: BACKEND-API-008.S6 — Runner raises after finishing
- **WHEN** the runner emits `run.finished` with `status="completed"` and then raises
- **THEN** the log still holds exactly one `run.finished` (`completed`), the backend appends nothing, and the project accepts a new run

### Requirement: BACKEND-API-009 — Run status endpoint
`GET /api/runs/{run_id}` SHALL return `{run_id, project_id, status, events}` where `status` is `running` until the run's `run.finished` event is stored and then equals that event's `status`, and `events` lists all stored events in `seq` order. An unknown run SHALL yield 404.

#### Scenario: BACKEND-API-009.S1 — Running run
- **WHEN** a run is in progress with `run.started` and one `step.started` stored, and a client requests it
- **THEN** `status` is `running` and `events` holds those two events in order

#### Scenario: BACKEND-API-009.S2 — Finished run
- **WHEN** a run finished with `budget_exceeded`
- **THEN** `status` is `budget_exceeded` and `events` is the complete log ending in `run.finished`

#### Scenario: BACKEND-API-009.S3 — Unknown run
- **WHEN** a client requests a run id that does not exist
- **THEN** the response is 404 with a `detail` message

### Requirement: BACKEND-API-010 — SSE event stream with replay, resume and live delivery
`GET /api/runs/{run_id}/events` SHALL respond with `text/event-stream` and send each stored event with `seq` greater than the resume point as one SSE message with `id: <seq>`, `event: agent_event` and `data: <AgentEvent JSON>`, followed by live events as they are emitted, and SHALL end the stream after sending `run.finished`. The resume point SHALL be the `after` query parameter if present, otherwise the `Last-Event-ID` header, otherwise 0. No event SHALL be sent twice or skipped between replay and live delivery. A finished run SHALL replay its full log and then close. An unknown run SHALL yield 404 and an `after` that is not a non-negative integer 422.

#### Scenario: BACKEND-API-010.S1 — Replay of a finished run
- **WHEN** a client opens the stream of a finished run with three events
- **THEN** the content type is `text/event-stream`, exactly three SSE messages with `id` 1 to 3, `event: agent_event` and the event JSON as `data` are received in order, and the stream then closes

#### Scenario: BACKEND-API-010.S2 — Resume with after
- **WHEN** a client opens the stream of a finished run with five events using `after=3`
- **THEN** only the messages with `id` 4 and 5 are received

#### Scenario: BACKEND-API-010.S3 — Resume with Last-Event-ID
- **WHEN** a client opens the stream with header `Last-Event-ID: 3` and no `after`, and another with `Last-Event-ID: 3` and `after=4`
- **THEN** the first receives events 4 and 5 and the second receives only event 5 (`after` takes precedence)

#### Scenario: BACKEND-API-010.S4 — Live delivery without gaps or duplicates
- **WHEN** a client subscribes to a running run after two events were stored and the runner then emits three more events ending with `run.finished`
- **THEN** the client receives `seq` 1 to 5 exactly once each, in order, and the stream closes after `run.finished`

#### Scenario: BACKEND-API-010.S5 — Unknown run and invalid after
- **WHEN** a client opens the stream of an unknown run, or of a known run with `after=-1` or `after=abc`
- **THEN** the unknown run yields 404 and the invalid `after` yields 422

### Requirement: BACKEND-API-011 — Run cancellation
`POST /api/runs/{run_id}/cancel` SHALL set the run's cancellation flag read by the runner's `cancelled()` predicate and respond 202. The run SHALL end with `run.finished` of `status="cancelled"`. If the runner has not ended within the configured grace period after cancellation was requested, the backend SHALL cancel the runner's task and then, ONLY IF no `run.finished` is stored yet, close open steps and append `run.finished` with `status="cancelled"` itself; when the runner emitted its own cancelled finish while handling the task cancellation, the backend SHALL add nothing, so exactly one `run.finished` exists. Cancelling a run that already finished SHALL respond 200 and append no event; an unknown run SHALL yield 404.

#### Scenario: BACKEND-API-011.S1 — Cooperative cancel
- **WHEN** a client cancels a running run whose runner polls `cancelled()` and then emits `run.finished` with `status="cancelled"`
- **THEN** the response is 202, the runner observes `cancelled()` as true, and `GET /api/runs/{run_id}` reports `cancelled`

#### Scenario: BACKEND-API-011.S2 — Unresponsive runner is cancelled by the backend
- **WHEN** a client cancels a run whose runner blocks ignoring `cancelled()`, with an open step, and the grace period elapses
- **THEN** the runner task is cancelled, a `step.finished` (error) for the open step and `run.finished` with `status="cancelled"` are stored, and the project accepts a new run

#### Scenario: BACKEND-API-011.S5 — Runner finishes itself during forced cancel
- **WHEN** a client cancels a run whose runner ignores `cancelled()`, the grace period elapses, and the runner, on receiving the task cancellation, emits `step.finished` (error) for its open step and `run.finished` with `status="cancelled"` before re-raising
- **THEN** the log holds exactly one `run.finished` (`cancelled`) and one `step.finished` for that step, the backend appends nothing further, and the project accepts a new run

#### Scenario: BACKEND-API-011.S3 — Cancel after finish is a no-op
- **WHEN** a client cancels a run that has already finished
- **THEN** the response is 200 and the event log is unchanged

#### Scenario: BACKEND-API-011.S4 — Cancel unknown run
- **WHEN** a client cancels a run id that does not exist
- **THEN** the response is 404 with a `detail` message

### Requirement: BACKEND-API-012 — List runs of a project
`GET /api/projects/{id}/runs` SHALL return `[{run_id, status, created_at}]` for every run of the project, oldest first, including runs that never produced an assistant message (for example runs that failed early or are still running). `status` SHALL follow BACKEND-API-009 (`running` until `run.finished` is stored, then that event's status). An unknown project SHALL yield 404 with a `{"detail": ...}` body.

#### Scenario: BACKEND-API-012.S1 — Ordered list including a run without an assistant message
- **WHEN** a project has a first run that failed before emitting any `assistant.message` and a second run that is still running, and a client requests `/api/projects/{id}/runs`
- **THEN** the response is 200 with two entries, oldest first, with statuses `failed` and `running` and each holding `run_id` and `created_at`

#### Scenario: BACKEND-API-012.S2 — Unknown project
- **WHEN** a client requests `/api/projects/{id}/runs` for an id that does not exist
- **THEN** the response is 404 with a `detail` message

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

### Requirement: BACKEND-API-030 — List projects
`GET /api/projects` SHALL return a JSON array of all projects, newest activity first. Each item SHALL have exactly the keys `id`,
`name`, `created_at`, `updated_at`, `message_count` and `revision_count`. `updated_at` SHALL be the latest of the project's
`created_at` and the creation time of its messages, revisions and runs. With no projects the response SHALL be `[]`.

#### Scenario: BACKEND-API-030.S1 — Empty database
- **WHEN** `GET /api/projects` is called on an app with no projects
- **THEN** the response is 200 with body `[]`

#### Scenario: BACKEND-API-030.S2 — Item shape and counts
- **WHEN** a project has two messages and one revision and `GET /api/projects` is called
- **THEN** the single item has exactly the keys `id`, `name`, `created_at`, `updated_at`, `message_count` and `revision_count`, with `message_count` 2 and `revision_count` 1

#### Scenario: BACKEND-API-030.S3 — Newest activity first
- **WHEN** project A is created before project B, and then a message is added to A
- **THEN** the list returns A before B

#### Scenario: BACKEND-API-030.S4 — An empty project reports its creation time
- **WHEN** a project has no messages, revisions or runs
- **THEN** its `updated_at` equals its `created_at` and both counts are 0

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

### Requirement: BACKEND-API-040 — Restoring a revision creates a new revision and deletes nothing
`POST /api/projects/{id}/revisions/{n}/restore` SHALL create a new revision whose `parts` are a copy of revision `n`'s parts, whose `number` is the project's highest number plus one, whose `run_id` is `null` and whose `summary` is `Restored from Rev.NN` (`NN` = `n` zero-padded to two digits), and answer 201 with that revision. Revision `n` and every other stored revision SHALL stay untouched; restoring SHALL never delete or rewrite a revision, including a revision whose verification failed. The endpoint SHALL answer 404 for an unknown project or revision and 409 while a run is active for the project, and in both cases create no revision.

#### Scenario: BACKEND-API-040.S1 — Restore appends a copy and leaves the original untouched
- **WHEN** a project has revisions 1 (two parts) and 2 (three parts) and revision 1 is restored
- **THEN** the answer is 201 with revision 3 whose parts equal revision 1's parts and whose summary is `Restored from Rev.01`, `GET /revisions` lists three revisions, and revision 1 and 2 are byte-for-byte what they were

#### Scenario: BACKEND-API-040.S2 — Restore never deletes
- **WHEN** revision 1 is restored twice in a row after a failed-verification revision 2 exists
- **THEN** revisions 1 to 4 all exist afterwards, revision 2 still has its parts, and the current revision is 4

#### Scenario: BACKEND-API-040.S3 — Unknown targets and an active run create nothing
- **WHEN** restore is requested for an unknown project, for revision 99, and for a project with a running run
- **THEN** the answers are 404, 404 and 409, and the revision count is unchanged each time

### Requirement: BACKEND-API-041 — Two revisions can be diffed by part
`GET /api/projects/{id}/revisions/{a}/diff/{b}` SHALL answer `{from, to, added, removed, modified, requirements_preserved}` where `added` holds the ids of parts present in `b` but not in `a`, `removed` the ids present in `a` but not in `b` (both sorted), and `modified` one `{part_id, fields}` per part present in both whose stored data differs, with `fields` the sorted names of the differing `Part` fields. `requirements_preserved` SHALL be `null` until requirements exist. Swapping `a` and `b` SHALL swap `added` and `removed` and keep `modified`. Diffing a revision with itself gives three empty lists. An unknown project or revision SHALL answer 404.

#### Scenario: BACKEND-API-041.S1 — Added, removed and modified parts
- **WHEN** revision 1 holds `P-001`, `P-002` and revision 2 holds `P-002` (moved), `P-003`
- **THEN** the diff from 1 to 2 is `added ["P-003"]`, `removed ["P-001"]`, `modified [{part_id: "P-002", fields: ["position_mm"]}]` and `requirements_preserved` is `null`

#### Scenario: BACKEND-API-041.S2 — The diff is symmetric in added and removed
- **WHEN** the diff is requested from 2 to 1 and from 1 to 1
- **THEN** the first has `added ["P-001"]`, `removed ["P-003"]` and the same `modified`, and the second has empty `added`, `removed` and `modified`

#### Scenario: BACKEND-API-041.S3 — Unknown targets are 404
- **WHEN** the diff is requested for an unknown project, and for a known project with an unknown revision on either side
- **THEN** each answer is 404

### Requirement: BACKEND-API-043 — Locking a part is a project change
`POST /api/projects/{id}/parts/{part_id}/lock` with `{"locked": true|false}` SHALL create a new revision whose parts equal the current revision's parts except that part `part_id` has `locked` set to the requested value, with the summary `Lock P-003` or `Unlock P-003` and `run_id` null, and answer 200 with that revision. When the part already has the requested state, no revision SHALL be created and the current revision SHALL be answered. An unknown project, project without a revision or part SHALL answer 404 and a project with an active run 409; neither creates a revision.

#### Scenario: BACKEND-API-043.S1 — Locking creates a revision with the flag set
- **WHEN** part `P-002` of the current revision 1 is locked and then unlocked
- **THEN** the first answer is revision 2 with `P-002.locked` true and every other field and part equal to revision 1, the second is revision 3 with `locked` false, and revisions 1 and 2 are unchanged

#### Scenario: BACKEND-API-043.S2 — Asking for the current state changes nothing
- **WHEN** an unlocked part is "unlocked" and a locked part is "locked"
- **THEN** both answers are the current revision and the revision count is unchanged

#### Scenario: BACKEND-API-043.S3 — Unknown targets and an active run
- **WHEN** the lock is requested for an unknown project, for a project without revisions, for an unknown part, and for a project with a running run
- **THEN** the answers are 404, 404, 404 and 409 and no revision is created

### Requirement: BACKEND-API-044 — The locked flag is part of the stored part
`Part` SHALL have `locked: bool` defaulting to `false`; a revision stored before the field existed SHALL read back with `locked` false; the flag SHALL survive the store round trip and be part of `GET /revisions/{n}` bodies.

#### Scenario: BACKEND-API-044.S1 — Old rows default to unlocked, new rows keep the flag
- **WHEN** a stored revision row whose `parts_json` has no `locked` key is read, and a revision with a locked part is stored and read
- **THEN** the first part has `locked` false and the second `locked` true

### Requirement: BACKEND-API-045 — A waiting question is answered over HTTP
`POST /api/runs/{run_id}/answer` with `{"answer": "<non-blank text, at most 2000 characters>"}` SHALL deliver the text to the question the run is waiting on (`ask_user`) and answer 202. An unknown run SHALL answer 404 and a run that is not waiting for an answer 409; a blank or longer answer SHALL answer 422. The endpoint SHALL exist only when the app was composed with a question broker; the stored events SHALL contain the answer only as the output of the `ask_user` step.

#### Scenario: BACKEND-API-045.S1 — The answer reaches the waiting question
- **WHEN** a run waits on a question and the answer "oak" is posted
- **THEN** the answer is 202 and the waiting call returns "oak"

#### Scenario: BACKEND-API-045.S2 — Nothing waits, unknown run, bad body
- **WHEN** an answer is posted to a run that waits for nothing, to an unknown run id, and with a blank answer
- **THEN** the answers are 409, 404 and 422
