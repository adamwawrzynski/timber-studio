## MODIFIED Requirements

### Requirement: WEB-FRONTEND-034 — The top bar shows whether the current design is verified
`api/client.ts` SHALL provide `getVerification(projectId)` calling `GET /api/projects/{id}/verification` and returning `{ revision_number: number | null, report: VerificationReport | null, stale: boolean }`. A `useVerification` hook SHALL fetch it on mount and again whenever the current revision number changes or the number of finished runs changes, ignoring responses that were superseded by a newer request, and keep the last good value when a request fails. `TopBar` SHALL show a verification chip inside the revision button (WEB-FRONTEND-060), only when a revision exists: the pill for the report's verdict when `stale` is false, the stale pill (with the report's revision) when `stale` is true, and the "Not verified" pill when `report` is `null`. The revision button (WEB-FRONTEND-060) SHALL sit inside a `role="status"` element so a change is announced politely.

#### Scenario: WEB-FRONTEND-034.S1 — A current report shows its verdict
- **WHEN** the project has revision 6 and the endpoint answers a non-stale report with verdict `PASS`
- **THEN** the top bar shows, inside a `role="status"` element, the revision button with "Rev.06" followed by the "Pass" pill

#### Scenario: WEB-FRONTEND-034.S2 — A newer revision turns the chip stale
- **WHEN** the endpoint first answers a `PASS` report for revision 6 and, after the current revision becomes 7, answers `stale: true` with a report whose `revision_number` is 6
- **THEN** the chip changes from "Pass" to "Stale" with "Rev.06" struck through, and the endpoint was requested again exactly because the revision number changed

#### Scenario: WEB-FRONTEND-034.S3 — No report and no revision
- **WHEN** a project has a revision but the endpoint answers `report: null`, and when a project has no revision
- **THEN** the first shows "Not verified" and the second shows no chip and makes no request

#### Scenario: WEB-FRONTEND-034.S4 — A run ending refreshes the chip, failures keep the last value
- **WHEN** a run finishes (the finished-run count changes) and the endpoint then answers with verdict `INCONCLUSIVE`, and a later refresh request fails with a network error
- **THEN** the chip shows "Inconclusive" after the first refresh, and still shows "Inconclusive" after the failed one, with no new alert shown

## ADDED Requirements

### Requirement: WEB-FRONTEND-060 — The revision and checks are one button
`TopBar` SHALL render, when a revision exists, a single `<button>` named by the revision label and the verification state: `Rev.NN`, the verification chip of WEB-FRONTEND-034 (the verdict pill with its shape and label, WEB-FRONTEND-031) and, for a non-stale report, the text `<passed> of <required> checks` where `required` is the number of `required` checks of the report and `passed` how many of them are `PASS`. A stale report SHALL show the stale shape with "Stale" and the struck-through revision instead of the count; a missing report SHALL show "Not verified". The button SHALL carry `aria-haspopup="dialog"` and `aria-expanded`, be at least 44 px high, and it SHALL sit inside the `role="status"` element of WEB-FRONTEND-034 (a status role is not valid on a button itself).

#### Scenario: WEB-FRONTEND-060.S1 — A verified design reads "3 of 4 checks"
- **WHEN** the top bar renders revision 6 with a non-stale report of four required checks, three `PASS` and one `FAIL`
- **THEN** one button contains "Rev.06", the "Needs repair" pill (a failing required check) and "3 of 4 checks", and `aria-expanded` is `false`

#### Scenario: WEB-FRONTEND-060.S2 — Stale and unverified states have no count
- **WHEN** the top bar renders a stale report of revision 5 while revision 6 is current, and a revision whose report is `null`
- **THEN** the first button shows "Stale" with "Rev.05" struck through and no "checks" count, the second shows "Not verified" and no count

### Requirement: WEB-FRONTEND-061 — The popover lists checks and revisions
Activating the button SHALL open a popover (`role="dialog"`, labelled, no scrim, the viewport stays live) holding: the checks of the current report, one row per check with the status as shape plus label (six distinct shapes), the check id, its message and part ids, and a "required" marker; and the revisions newest first (`GET /revisions`), each row with `Rev.NN`, its summary, the number of parts, and the buttons **Compare** and **Restore** (the current revision has neither). The link "Open full history" SHALL be rendered only when an `onOpenHistory` handler is supplied. While the lists load the popover SHALL show a loading line, and a failed load SHALL show an error line with a retry.

#### Scenario: WEB-FRONTEND-061.S1 — All six statuses are visible with distinct shapes
- **WHEN** the popover opens for a fixture report with one check per status (`PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE`, `STALE`)
- **THEN** six rows show six different status labels, each with its own `svg` shape, and the required checks are marked "required"

#### Scenario: WEB-FRONTEND-061.S2 — Revisions, actions and the history link
- **WHEN** the popover opens for a project with revisions 1 to 3 (current 3) without an `onOpenHistory` handler, and again with one
- **THEN** the list shows Rev.03, Rev.02, Rev.01 in that order, Rev.01 and Rev.02 each have "Compare" and "Restore", Rev.03 has neither, and "Open full history" appears only in the second case and calls the handler

#### Scenario: WEB-FRONTEND-061.S3 — Loading and failure of the revision list
- **WHEN** the revision request is pending and later a second popover open fails with a network error
- **THEN** the popover first shows a loading line, and after the failure an error line with a "Retry" button that requests the list again

### Requirement: WEB-FRONTEND-062 — The popover is keyboard and screen-reader operable
Opening the popover SHALL move focus to its first focusable element; Tab and Shift+Tab SHALL cycle within it; `Esc` SHALL close it and return focus to the button, and that `Esc` SHALL NOT also clear the part selection (WEB-FRONTEND-010) or close the step drawer; a pointer press outside SHALL close it without stealing focus; the button toggles it. The popover SHALL be named through `aria-labelledby`, every action button SHALL be at least 44 px high and have a visible focus style, and no action SHALL rely on colour alone.

#### Scenario: WEB-FRONTEND-062.S1 — Focus enters, is trapped, and returns on Escape
- **WHEN** the button is activated by keyboard, Tab is pressed past the last focusable element, and then `Esc` is pressed
- **THEN** focus first lands inside the dialog, Tab wraps to the first element, the dialog closes on `Esc` and the button has focus again with `aria-expanded` back to `false`

#### Scenario: WEB-FRONTEND-062.S2 — Outside press closes
- **WHEN** the popover is open and the user presses outside it
- **THEN** it closes and `aria-expanded` is `false`

### Requirement: WEB-FRONTEND-063 — Restore adopts the new revision
**Restore** SHALL call `POST /revisions/{n}/restore`; on success the returned revision SHALL become the current revision of the project (viewport, top bar and chat context follow it through `adoptRevision` in `useProject`), the verification SHALL be refetched because the revision number changed, the popover SHALL close and the new revision SHALL be announced politely ("Restored from Rev.NN as Rev.MM"). On failure the popover SHALL stay open with the message in a `role="alert"` element and the current revision SHALL be unchanged. While the request is pending the Restore buttons SHALL be disabled.

#### Scenario: WEB-FRONTEND-063.S1 — A successful restore changes the current revision
- **WHEN** Restore is activated on Rev.01 while Rev.03 is current and the backend answers revision 4
- **THEN** `restoreRevision(projectId, 1)` was called once, the top-bar button now reads "Rev.04", the popover is closed and the announcement mentions Rev.01 and Rev.04

#### Scenario: WEB-FRONTEND-063.S2 — A failed restore keeps everything as it was
- **WHEN** the restore request fails with status 409
- **THEN** the popover stays open, a `role="alert"` element shows the backend message, and the button still reads "Rev.03"

### Requirement: WEB-FRONTEND-064 — Compare summarises a revision against the current one
**Compare** on a revision SHALL expand, below its row, a summary read from `GET /revisions/{n}/diff/{current}` and `GET /revisions/{n}/verification`: the counts of added, removed and modified parts (as text, never colour alone), the part ids of each non-empty group, and the verdict of that revision's report as a verdict pill ("Not verified" when it has none). Activating Compare again collapses it (`aria-expanded`). A failed request SHALL show an inline error and keep the row usable.

#### Scenario: WEB-FRONTEND-064.S1 — Compare shows counts and the other revision's verdict
- **WHEN** Compare is activated on Rev.01 while Rev.03 is current, the diff answers one added, one removed and two modified parts and Rev.01's report has verdict `REPAIR`
- **THEN** the row expands with "1 added", "1 removed", "2 modified", the part ids and the "Needs repair" pill, and `aria-expanded` is `true`

#### Scenario: WEB-FRONTEND-064.S2 — Compare failure is local
- **WHEN** the diff request fails
- **THEN** an inline error appears in that row, the other rows and the Restore button still work

### Requirement: WEB-FRONTEND-065 — API client for revision history
`api/client.ts` SHALL provide `listRevisions(projectId)`, `restoreRevision(projectId, n)` (POST), `getRevisionDiff(projectId, a, b)` and `getRevisionVerification(projectId, n)` calling the endpoints of BACKEND-API-040, 041 and VERIFY-012, with the types `RevisionDiff` and `RevisionVerification` in `api/types.ts`.

#### Scenario: WEB-FRONTEND-065.S1 — Calls hit the documented paths
- **WHEN** the four functions are called with a stubbed `fetch`
- **THEN** the requests are `GET /api/projects/p/revisions`, `POST /api/projects/p/revisions/2/restore`, `GET /api/projects/p/revisions/1/diff/3` and `GET /api/projects/p/revisions/2/verification`, and the parsed bodies are returned
