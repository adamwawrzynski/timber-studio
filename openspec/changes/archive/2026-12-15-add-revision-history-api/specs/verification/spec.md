## ADDED Requirements

### Requirement: VERIFY-012 — The verification report of any revision can be read
`GET /api/projects/{id}/revisions/{n}/verification` SHALL answer `{revision_number, report, stale}` where `report` is the newest successful `verify_design` step output that validates as a `VerificationReport` (as VERIFY-008.S5 requires of the latest report) over the project's stored runs whose `revision_id` is the id of revision `n`, or `null` when that revision was never verified, and `stale` is always `false` (a report is bound to its own revision; it is the project-level `GET /verification` that reports staleness against the current revision). The report SHALL be derived from stored events only: no check runs on the request. An unknown project or revision SHALL answer 404. `latest_report` SHALL keep its behaviour.

#### Scenario: VERIFY-012.S1 — An older revision keeps its own report
- **WHEN** revision 1 was verified with verdict `REPAIR` in a run, revision 2 was verified with `PASS` in a later run, and the verification of revision 1 is requested
- **THEN** the answer holds revision 1's `REPAIR` report with `stale` false, and the project-level `GET /verification` still answers revision 2's report

#### Scenario: VERIFY-012.S2 — A revision that was never verified has no report
- **WHEN** a restored revision (created without any verification) is requested
- **THEN** the answer is `report: null`, `stale: false` and no check was run

#### Scenario: VERIFY-012.S3 — Unknown targets are 404
- **WHEN** the verification is requested for an unknown project and for an unknown revision
- **THEN** both answers are 404
