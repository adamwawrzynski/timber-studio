## Why

UI v2 Phase 3.1 (`docs/design/implementation-plan.md`): the revision/checks popover (Phase 3.2) needs to restore an earlier revision, to compare two revisions and to show the
verification result of any revision, not only the latest. Today the backend has `GET /revisions`, `GET /revisions/{n}` and one project-level `GET /verification`.
"Restore always creates a new revision. A failed revision stays in the history" (`v2-ui-reference.md`).

## What Changes

- `POST /api/projects/{id}/revisions/{n}/restore` creates a **new** revision that copies the parts of revision `n` with the summary `Restored from Rev.NN`; nothing is ever deleted or rewritten. The summary is the store-level record that tells the history why the revision exists. Refused with 409 while a run is active (a run and a restore would race for the next revision number).
- `GET /api/projects/{id}/revisions/{a}/diff/{b}` answers `{from, to, added, removed, modified[{part_id, fields}], requirements_preserved}`; `requirements_preserved` is `null` until Phase 5.2 provides requirements.
- `GET /api/projects/{id}/revisions/{n}/verification` answers the verification report derived from the stored events for exactly that revision (never marked stale: a report is bound to its revision), or `report: null` when that revision was never verified.
- New module `src/api/revisions_routes.py`; the report lookup moves to a reusable function next to `latest_report` in `src/api/verification_routes.py`.
- `docs/design/event-contract.md` documents the three endpoints.

Out of scope: the popover and History/Compare UI (separate change / Phase 3.3), restoring parts that were locked (restore copies the flag as stored).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `backend-api`: adds BACKEND-API-040 (restore), BACKEND-API-041 (diff).
- `verification`: adds VERIFY-012 (verification report per revision).

## Impact

`src/api/revisions_routes.py` (new), `src/api/verification_routes.py`, `src/api/app.py` (one `include_router` line), `docs/design/event-contract.md`, tests under `tests/`. No schema change to the store (revisions are append-only rows already), no new event type, no new dependency.
No ADR: purely additive requirements.
