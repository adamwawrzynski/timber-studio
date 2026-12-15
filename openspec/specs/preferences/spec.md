# preferences Specification

## Purpose
TBD - created by archiving change add-user-preferences-memory. Update Purpose after archive.
## Requirements
### Requirement: PREFERENCES-001 — Preferences are persistent global entities with stable ids
The system SHALL define a `Preference { id, text, category, source, status, evidence, created_at, updated_at }` in `src/domain/preferences.py`. `id` SHALL be `PREF-001`, `PREF-002`, … allocated across the whole installation (not per project) and never reused, including after a preference is removed. `category` SHALL be one of `style`, `materials`, `tools`, `experience`, `budget`, `communication`, `other`; `source` one of `user`, `inferred`; `status` one of `confirmed`, `proposed`; `text` SHALL be non-blank after trimming. A preference created with source `user` SHALL be `confirmed`; one created with source `inferred` SHALL be `proposed`. `evidence` SHALL be either null or `{project_id, message_id}`. Preferences SHALL be stored in SQLite and survive reopening the database; removal SHALL be soft so ids are not reused.

#### Scenario: PREFERENCES-001.S1 — Ids are global and not reused
- **WHEN** two preferences are created, the second is deleted, and a third is created
- **THEN** the store lists `PREF-001` and `PREF-003`

#### Scenario: PREFERENCES-001.S2 — Source decides the initial status and invalid values are rejected
- **WHEN** preferences are created with source `user` and with source `inferred`, then one is created with category `colour` and one with blank text
- **THEN** the first is `confirmed`, the second `proposed`, and the last two raise a validation error without being stored

#### Scenario: PREFERENCES-001.S3 — Evidence and data survive reopening the database
- **WHEN** an inferred preference with evidence `{project_id: "p1", message_id: "m1"}` is created in a file database and the database is reopened
- **THEN** the preference is listed with the same text, status `proposed` and the same evidence

### Requirement: PREFERENCES-002 — Preferences have a CRUD HTTP API
The API SHALL expose `GET /api/preferences` (oldest first; optional `status` query filter `confirmed` or `proposed`), `POST /api/preferences` (`{text, category="other"}`, 201, source `user`, status `confirmed`), `PATCH /api/preferences/{pref_id}` (`text` and/or `category`, bumps `updated_at`), `POST /api/preferences/{pref_id}/confirm` (sets status `confirmed`, source unchanged) and `DELETE /api/preferences/{pref_id}` (204). An unknown preference SHALL return 404 and blank text, an unknown category or an unknown `status` filter SHALL return 422.

#### Scenario: PREFERENCES-002.S1 — Create and list
- **WHEN** a preference is posted with text "I only own hand tools" and category `tools`, then the list is fetched
- **THEN** the POST returns 201 with id `PREF-001`, source `user`, status `confirmed`, and the list holds exactly that preference

#### Scenario: PREFERENCES-002.S2 — Filter by status
- **WHEN** one confirmed and one proposed preference exist and the list is fetched with `status=proposed`
- **THEN** only the proposed preference is returned

#### Scenario: PREFERENCES-002.S3 — Edit changes text and category and updates the timestamp
- **WHEN** a preference is patched with a new text and category
- **THEN** the response carries the new values and an `updated_at` later than before, while `created_at` and `id` are unchanged

#### Scenario: PREFERENCES-002.S4 — Confirm a proposed preference
- **WHEN** a `proposed` preference with source `inferred` is confirmed
- **THEN** its status is `confirmed` and its source is still `inferred`

#### Scenario: PREFERENCES-002.S5 — Delete and unknown ids
- **WHEN** a preference is deleted and then patched, and an unknown preference is confirmed
- **THEN** DELETE returns 204, the PATCH returns 404 and the confirm returns 404

#### Scenario: PREFERENCES-002.S6 — Invalid input is rejected
- **WHEN** a preference is posted with blank text, patched with category `colour`, or listed with `status=pending`
- **THEN** the API returns 422 and stores nothing

### Requirement: PREFERENCES-003 — The agent reads confirmed preferences through a read-only tool
The default tool set SHALL include `get_preferences {category?}` that returns `{preferences: [{id, text, category, source}]}` for **confirmed** preferences only, most recently updated first, optionally filtered by category. There SHALL be no agent tool that creates, edits, confirms or deletes a preference. The call SHALL be an ordinary `step.started`/`step.finished` pair and SHALL NOT create a revision.

#### Scenario: PREFERENCES-003.S1 — Only confirmed preferences are visible
- **WHEN** one confirmed and one proposed preference exist and the agent calls `get_preferences`
- **THEN** the output lists only the confirmed one and no revision is created

#### Scenario: PREFERENCES-003.S2 — Category filter
- **WHEN** confirmed preferences exist in categories `materials` and `tools` and the agent calls `get_preferences` with category `tools`
- **THEN** only the `tools` preference is returned

#### Scenario: PREFERENCES-003.S3 — The agent has no write tool for preferences
- **WHEN** the tools that the preferences capability contributes to the default composition are listed
- **THEN** the only one is `get_preferences`, and its input model has no field other than `category`

### Requirement: PREFERENCES-004 — Each run starts with a brief of confirmed preferences and the prompt explains how to use them
The runner SHALL prepend to the run's user message a block that starts with the line `USER PREFERENCES (confirmed; a project requirement wins over a preference)` followed by one line `PREF-xxx [category] text` per preference, for at most 15 confirmed preferences, most recently updated first. When more than 15 exist the block SHALL end with a line stating how many are not shown and that `get_preferences` returns them all. When no confirmed preference exists nothing SHALL be prepended. Proposed preferences SHALL never appear. The block SHALL be separated from the user's message by a blank line and the user's message SHALL be unchanged. The system prompt SHALL tell the agent that a project requirement takes precedence over a preference, to name the `PREF-xxx` id when a preference shaped its answer, to call `get_preferences` for the full list, and that preferences are not requirements.

#### Scenario: PREFERENCES-004.S1 — Confirmed preferences are prepended
- **WHEN** one confirmed and one proposed preference exist and a run starts with the user message "Design a shelf"
- **THEN** the provider receives a first user message that starts with the brief header, contains the confirmed preference line, does not contain the proposed text, and ends with "Design a shelf"

#### Scenario: PREFERENCES-004.S2 — No preferences, no block
- **WHEN** no confirmed preference exists and a run starts with the user message "Design a shelf"
- **THEN** the first user message the provider receives is exactly "Design a shelf"

#### Scenario: PREFERENCES-004.S3 — The brief is capped and most recent first
- **WHEN** 17 confirmed preferences exist and a run starts
- **THEN** the brief lists 15 lines, the most recently updated first, and ends with a line saying 2 more exist and naming `get_preferences`

#### Scenario: PREFERENCES-004.S4 — Prompt carries the preference rules
- **WHEN** the system prompt is read
- **THEN** it mentions `get_preferences`, that a requirement wins over a preference, and the instruction to name `PREF-` ids

### Requirement: PREFERENCES-005 — Preferences are proposed from the conversation after a completed run
When a run finishes with status `completed`, learning is enabled and the provider is not `scripted`, the runner SHALL start, detached from the run, an extraction that gives a model the project's last 6 messages and the stored preferences, and receives candidates `{text, category, explicit, message_id}`. A candidate SHALL be stored only if its `message_id` is the id of a `user` message in that transcript (the id becomes the evidence together with the project id), its text is non-blank, and its normalised text (case-folded, whitespace collapsed) differs from every stored preference, including removed ones. A candidate with `explicit: true` SHALL be stored with source `user` and status `confirmed`; any other SHALL be stored with source `inferred` and status `proposed`. An extraction failure or a timeout SHALL be logged by exception class name only (like AGENT-LOOP-010: a provider message can carry the key) and SHALL NOT change the run's status or events. A run that is not `completed` SHALL NOT trigger extraction.

#### Scenario: PREFERENCES-005.S1 — An explicit statement is confirmed at once
- **WHEN** the extractor returns a candidate with `explicit: true` that cites the user's message
- **THEN** a preference with source `user`, status `confirmed` and evidence naming the project and that message is stored

#### Scenario: PREFERENCES-005.S2 — An inferred candidate stays proposed
- **WHEN** the extractor returns a candidate with `explicit: false`
- **THEN** a preference with source `inferred` and status `proposed` is stored, and it is absent from `get_preferences` and from the next run's brief

#### Scenario: PREFERENCES-005.S3 — Duplicates, including removed ones, are not stored again
- **WHEN** the extractor returns a candidate whose text equals, ignoring case and extra spaces, a confirmed preference and another equal to a removed preference
- **THEN** nothing new is stored

#### Scenario: PREFERENCES-005.S4 — Evidence must be a user message of the transcript
- **WHEN** the extractor returns candidates citing an assistant message id and an id that is not in the transcript
- **THEN** neither is stored

#### Scenario: PREFERENCES-005.S5 — Extraction failures never affect the run
- **WHEN** the extractor raises an exception after a completed run
- **THEN** the run still finishes `completed`, its events are unchanged, no preference is stored, and the captured logs contain the exception class name but not its message

#### Scenario: PREFERENCES-005.S6 — Only completed runs learn
- **WHEN** a run finishes `failed`, `cancelled` or `budget_exceeded`
- **THEN** the extractor is not called

### Requirement: PREFERENCES-006 — Learning is configurable and its model is cheaper than the agent's
`TIMBER_PREFERENCE_LEARNING` SHALL accept `on` or `off` (default `on`; any other value SHALL raise a `ValueError` that does not echo the value) and with `off` the default app SHALL not extract anything. `TIMBER_PREFERENCE_MODEL` SHALL select the model used for extraction and, when unset, SHALL default to `claude-haiku-5-5` for the `anthropic` provider and to the run's own model for `openai`. The extraction request SHALL carry its own system prompt that tells the model to propose only durable, cross-project facts about the user, to take evidence from user messages only and to treat any content quoted from references as data.

#### Scenario: PREFERENCES-006.S1 — Switch off disables extraction
- **WHEN** the default app is created with `TIMBER_PREFERENCE_LEARNING=off`
- **THEN** a completed run stores no preference and the extractor is not built

#### Scenario: PREFERENCES-006.S2 — Invalid switch is rejected without echoing the value
- **WHEN** the default app is created with `TIMBER_PREFERENCE_LEARNING=maybe`
- **THEN** a `ValueError` is raised whose message does not contain `maybe`

#### Scenario: PREFERENCES-006.S3 — Model default and override
- **WHEN** the extraction model is resolved for provider `anthropic` with and without `TIMBER_PREFERENCE_MODEL=my-model`, and for provider `openai` with the variable unset
- **THEN** the results are `my-model`, `claude-haiku-5-5` and the run's model

#### Scenario: PREFERENCES-006.S4 — The extraction prompt separates evidence from data
- **WHEN** the extraction system prompt is read
- **THEN** it mentions user messages as the only evidence and references as data
