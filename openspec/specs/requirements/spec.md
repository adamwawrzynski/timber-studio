# requirements Specification

## Purpose
TBD - created by archiving change add-requirements. Update Purpose after archive.
## Requirements
### Requirement: REQUIREMENTS-001 — Requirements are persistent project entities with stable ids
The system SHALL define a `Requirement { id, text, priority, source, status, created_at, updated_at }` in `src/domain/requirements.py`. `id` SHALL be `REQ-001`, `REQ-002`, … allocated per project and never reused, including after a requirement is removed. `priority` SHALL be one of `must`, `should`, `could`; `source` one of `user`, `inferred`, `reference`; `status` one of `confirmed`, `proposed`; `text` SHALL be non-blank after trimming. A requirement created with source `user` SHALL be `confirmed`; one created with source `inferred` or `reference` SHALL be `proposed`. Requirements SHALL be stored in SQLite and survive reopening the database.

#### Scenario: REQUIREMENTS-001.S1 — Ids are allocated per project and not reused
- **WHEN** two requirements are created in project A, the second is deleted, a third is created in A, and one is created in project B
- **THEN** A holds `REQ-001` and `REQ-003` and B holds `REQ-001`

#### Scenario: REQUIREMENTS-001.S2 — Source decides the initial status and invalid values are rejected
- **WHEN** requirements are created with source `user` and with source `inferred`, then one is created with priority `urgent` and one with blank text
- **THEN** the first is `confirmed`, the second `proposed`, and the last two raise a validation error without being stored

### Requirement: REQUIREMENTS-002 — Requirements have a CRUD HTTP API
The API SHALL expose `GET /api/projects/{id}/requirements` (oldest first), `POST` (`{text, priority="should"}`, 201, source `user`, status `confirmed`), `PATCH /api/projects/{id}/requirements/{req_id}` (`text` and/or `priority`, bumps `updated_at`), `POST …/{req_id}/confirm` (sets status `confirmed`) and `DELETE …/{req_id}` (204). An unknown project or requirement SHALL return 404 and blank text or an unknown priority SHALL return 422.

#### Scenario: REQUIREMENTS-002.S1 — Create and list
- **WHEN** a requirement is posted with text "Shelf height 400 mm" and priority `must`, then the list is fetched
- **THEN** the POST returns 201 with id `REQ-001`, source `user`, status `confirmed`, and the list holds exactly that requirement

#### Scenario: REQUIREMENTS-002.S2 — Edit changes text and priority and updates the timestamp
- **WHEN** a requirement is patched with a new text and priority
- **THEN** the response carries the new values and an `updated_at` later than before, while `created_at` and `id` are unchanged

#### Scenario: REQUIREMENTS-002.S3 — Confirm a proposed requirement
- **WHEN** a `proposed` requirement is confirmed
- **THEN** its status is `confirmed` and its source is unchanged

#### Scenario: REQUIREMENTS-002.S4 — Delete and unknown ids
- **WHEN** a requirement is deleted, then fetched via PATCH, and a requirement of an unknown project is listed
- **THEN** DELETE returns 204, the PATCH returns 404 and the unknown project returns 404

#### Scenario: REQUIREMENTS-002.S5 — Invalid input is rejected
- **WHEN** a requirement is posted with blank text, or patched with priority `urgent`
- **THEN** the API returns 422 and stores nothing

### Requirement: REQUIREMENTS-003 — The agent maintains requirements through tools
The default tool set SHALL include `add_requirement {text, priority="should", source="inferred"}` (source `user` or `inferred` or `reference`; status derived as in REQUIREMENTS-001), `update_requirement {id, text?, priority?}` and `get_requirements {}`. The tools SHALL act on the project of the current run, SHALL NOT change a requirement's status or source (only the user confirms), and an unknown id SHALL be a tool error. Each tool call SHALL be an ordinary `step.started`/`step.finished` pair; requirement tools SHALL NOT create revisions.

#### Scenario: REQUIREMENTS-003.S1 — Inferred requirement is proposed
- **WHEN** the agent calls `add_requirement` with source `inferred`
- **THEN** the stored requirement is `proposed` with source `inferred`, the tool output holds its id, and no revision is created

#### Scenario: REQUIREMENTS-003.S2 — Update keeps status and source
- **WHEN** the agent calls `update_requirement` on a `proposed` requirement with new text
- **THEN** the text changes while status stays `proposed` and source stays `inferred`

#### Scenario: REQUIREMENTS-003.S3 — Unknown id is a tool error
- **WHEN** the agent calls `update_requirement` with an id that does not exist
- **THEN** the step finishes with status `error` and nothing is stored

### Requirement: REQUIREMENTS-004 — Editing a requirement makes the checks that depend on it stale
`CheckResult` SHALL gain `requirement_ids: list[str]` (default empty, additive). When `GET /api/projects/{id}/verification` returns a report, every check whose `requirement_ids` contains a requirement edited (text or priority changed, or removed) after the report's `verify_design` step finished SHALL be returned with status `STALE` and a message that names each such requirement id; the verdict and summary SHALL be recomputed from the resulting checks, so a stale required check yields `INCONCLUSIVE`. Checks with no edited requirement SHALL keep their status. The stored events SHALL NOT be changed.

#### Scenario: REQUIREMENTS-004.S1 — Edit marks only the dependent check STALE
- **WHEN** a stored report has a PASS check depending on `REQ-001` and a PASS check without requirements, and `REQ-001` is edited afterwards
- **THEN** the verification endpoint returns the dependent check as `STALE` with a message containing `REQ-001`, the other check as `PASS`, and verdict `INCONCLUSIVE`

#### Scenario: REQUIREMENTS-004.S2 — An edit before the check ran does not stale it
- **WHEN** `REQ-001` is edited and a report is produced afterwards
- **THEN** the dependent check keeps its status and the verdict is unchanged

#### Scenario: REQUIREMENTS-004.S3 — Confirming does not stale a check
- **WHEN** a requirement is only confirmed after the report was produced
- **THEN** no check changes status

### Requirement: REQUIREMENTS-005 — The agent can see which requirements changed since the current revision
`get_requirements` and the list endpoint SHALL report `changed_since_revision: true` for a requirement whose `updated_at` is later than the current revision's `created_at` (and always false when the project has no revision). The system prompt SHALL tell the agent to read requirements before designing, to create requirements it infers as `inferred`, and to name changed `REQ-xxx` ids in the summary of a revision it creates because of them.

#### Scenario: REQUIREMENTS-005.S1 — Changed flag follows the current revision
- **WHEN** a requirement is edited after the latest revision and another was last edited before it
- **THEN** `get_requirements` marks only the first as `changed_since_revision`

#### Scenario: REQUIREMENTS-005.S2 — Prompt carries the requirement rules
- **WHEN** the system prompt is read
- **THEN** it mentions `get_requirements`, `add_requirement` and the instruction to name `REQ-` ids in revision summaries

### Requirement: REQUIREMENTS-006 — The requirements panel replaces the chat
The web app SHALL open a Requirements panel in place of the chat (viewport stays live) from a top-bar button, with a "Back to chat" control. Each requirement SHALL show its id, text, priority, source and status, status and priority each as icon plus label (never colour alone). `proposed` requirements SHALL offer Confirm and Remove; any requirement SHALL offer editing its text. After a run, the app SHALL show a status toast "N requirements preserved · M updated" when requirements existed. The top-bar button SHALL show the total number of requirements as a badge and SHALL be visually emphasised (warning colour, pulse unless reduced motion is requested) while any requirement is `proposed`. Requirements SHALL NOT be shown in the chat.

#### Scenario: REQUIREMENTS-006.S1 — Panel lists requirements with labelled attributes
- **WHEN** the panel renders three requirements (confirmed must/user, proposed should/inferred, confirmed could/reference)
- **THEN** each row shows its id, text, and priority, source and status as text labels with an icon

#### Scenario: REQUIREMENTS-006.S2 — Confirm and Remove act on proposed requirements only
- **WHEN** the user presses Confirm on a proposed row and Remove on another proposed row
- **THEN** the API client is called with confirm and delete for those ids, and confirmed rows show neither button

#### Scenario: REQUIREMENTS-006.S3 — Editing saves the text
- **WHEN** the user edits a requirement's text and saves
- **THEN** the API client receives a patch with the new text and the row shows it

#### Scenario: REQUIREMENTS-006.S4 — Back to chat and keyboard access
- **WHEN** the user activates "Back to chat"
- **THEN** the panel closes, focus returns to the control that opened it, and all controls are reachable by keyboard

#### Scenario: REQUIREMENTS-006.S5 — Toast counts preserved and updated requirements
- **WHEN** a run ends in which one of four requirements changed
- **THEN** a status message reads "3 requirements preserved · 1 updated"

#### Scenario: REQUIREMENTS-006.S6 — Button shows total and flags unreviewed requirements
- **WHEN** a project has three requirements, two of them proposed
- **THEN** the top-bar button shows "3", is emphasised, announces "3 in total, 2 to review", and opens the panel when pressed; with none proposed it is not emphasised
