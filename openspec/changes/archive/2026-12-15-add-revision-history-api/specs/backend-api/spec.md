## ADDED Requirements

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
