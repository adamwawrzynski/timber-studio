## ADDED Requirements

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
