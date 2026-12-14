## ADDED Requirements

### Requirement: WEB-FRONTEND-030 — A verification report is read from a step output, tolerantly
`web/src/verification/report.ts` SHALL export `parseVerificationReport(output)` which returns a typed `VerificationReport` when `output` is an object with a numeric `revision_number`, a string `summary`, a `verdict` of `PASS`, `REPAIR` or `INCONCLUSIVE`, a boolean `stale` and a `checks` array whose every item has a string `check_id`, a `status` of `PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE` or `STALE`, a boolean `required`, a string `message` and a string array `part_ids`; otherwise (including `null` and any other shape) it SHALL return `null` and never throw. `isVerificationStep(step)` SHALL be true only for a step named `verify_design` whose status is `ok` and whose output parses, whatever its `kind`. Unknown extra fields (for example `details`) SHALL be ignored.

#### Scenario: WEB-FRONTEND-030.S1 — A valid report parses, extra fields are ignored
- **WHEN** an output with verdict `REPAIR`, two checks (one carrying `details`) and an extra top-level field is parsed
- **THEN** the typed report is returned with the verdict, the two checks in order, and no `details` on the typed checks

#### Scenario: WEB-FRONTEND-030.S2 — Anything that is not a report is null
- **WHEN** `null`, `{}`, an output with `verdict: "FAIL"`, one with a check whose `status` is `"OK"`, and one whose `checks` is not an array are parsed
- **THEN** every call returns `null` and none throws

#### Scenario: WEB-FRONTEND-030.S3 — Only successful verify_design steps with a report count
- **WHEN** `isVerificationStep` is applied to a `kind="check"` and to a `kind="tool"` step named `verify_design` with a valid report, to an `error` step of that name, to a step named `add_part` and to a `verify_design` step whose output is not a report
- **THEN** it is true for the first two and false for the other three

### Requirement: WEB-FRONTEND-031 — The verdict pill conveys the verdict by shape, label and colour
`VerdictPill` SHALL render a verdict as an SVG shape icon, a text label from the i18n catalog and a tone class, so that colour is never the only carrier: `PASS` is a check-circle with the label "Pass" in the pass tone, `REPAIR` an octagon-cross with "Needs repair" in the fail tone, `INCONCLUSIVE` a question-mark circle with "Inconclusive" in a new `status--inconclusive` tone, and the stale variant a clock with "Stale" and the report's revision shown struck through (for example "Rev.04") in a new `status--stale` tone; a "Not verified" variant (dashed circle, `status--not-evaluated` tone) SHALL exist for a design without a report. The two new tone classes SHALL use the existing `--status-inconclusive-*` and `--status-stale-*` tokens. Per-check statuses SHALL be rendered by the same shape-plus-label rule, one distinct shape per status.

#### Scenario: WEB-FRONTEND-031.S1 — Each verdict has its own shape and label
- **WHEN** the pill renders for `PASS`, `REPAIR` and `INCONCLUSIVE`
- **THEN** each contains an `svg` and the text "Pass", "Needs repair" and "Inconclusive" respectively, and the three tone classes differ

#### Scenario: WEB-FRONTEND-031.S2 — The stale and not-verified variants
- **WHEN** the pill renders as stale for a report of revision 4, and as not verified
- **THEN** the stale pill shows a clock `svg`, the text "Stale" and "Rev.04" inside a struck-through element (`<s>`), the other shows a dashed-circle `svg` and "Not verified", and neither uses the pass tone

#### Scenario: WEB-FRONTEND-031.S3 — Tone classes are backed by the design tokens
- **WHEN** the stylesheet text is inspected
- **THEN** `.status--inconclusive` uses `--status-inconclusive-text` and `--status-inconclusive-tint`, and `.status--stale` uses `--status-stale-text` and `--status-stale-tint`, both of which are defined in `tokens.css`

### Requirement: WEB-FRONTEND-032 — A finished verification step shows its verdict on its step line
For a step satisfying `isVerificationStep`, `StepLine` SHALL show the verdict pill between the short result and the existing status badge; the short result (`output.summary`), the duration, the status badge, the click and keyboard behaviour that open the drawer, and every other step line SHALL stay unchanged. A running verification step SHALL show only the running indicator (no pill). A step that finished with status `error` SHALL keep the existing expanded, `role="alert"` error and no pill. When one run holds several verification steps (a `REPAIR` that was repaired and a later `PASS`), each line SHALL show the verdict of its own report, in event order; a line is never relabelled when a newer revision appears.

#### Scenario: WEB-FRONTEND-032.S1 — The pill appears next to the summary
- **WHEN** a run card renders a finished `verify_design` check step whose report has verdict `PASS` and summary "PASS - 4 of 4 required checks passed"
- **THEN** its line shows that summary, the pill "Pass" and the status text "ok", and activating the line still opens the drawer

#### Scenario: WEB-FRONTEND-032.S2 — Repair then pass in one run
- **WHEN** a run card renders two verification steps, the first with verdict `REPAIR` and the second with verdict `PASS` for a later revision
- **THEN** the card shows two lines in that order, "Needs repair" on the first and "Pass" on the second, and the first is not marked stale

#### Scenario: WEB-FRONTEND-032.S3 — Running, errored and ordinary steps have no pill
- **WHEN** the card renders a running `verify_design` step, a `verify_design` step that finished with status `error` and error text "RuntimeError", and a finished `add_part` step
- **THEN** none of the three lines contains a verdict pill, the errored line shows its error inside a `role="alert"` element, and the running line shows the text "running"

### Requirement: WEB-FRONTEND-033 — The step drawer lists the checks of a verification report
For a step satisfying `isVerificationStep`, the drawer's Details tab SHALL show, after the existing status and duration, the report's revision ("Rev.NN"), the verdict pill, the summary and an ordered list with one item per check: the check id in monospace, its status as shape plus label, the text "required" when `required` is true, its message and, when not empty, its part ids. The existing Input and Output JSON and the Raw tab SHALL remain. For any other step the drawer SHALL be unchanged.

#### Scenario: WEB-FRONTEND-033.S1 — Checks are listed in report order
- **WHEN** the drawer opens for a verification step whose report has four checks (`schema_validity` PASS, `geometry_validity` PASS, `part_interference` FAIL with parts `P-004` and `P-002`, `external_dimensions` NOT_EVALUATED with `required` false)
- **THEN** the dialog lists the four checks in that order, each with its id and a status shape and label, marks the first three "required", shows the failing check's message and `P-004`, `P-002`, and shows "Rev.NN" of the report with the "Needs repair" pill

#### Scenario: WEB-FRONTEND-033.S2 — Other steps keep the old drawer
- **WHEN** the drawer opens for a finished `add_part` step
- **THEN** no check list or verdict pill is rendered and the Input and Output JSON are shown as before

### Requirement: WEB-FRONTEND-034 — The top bar shows whether the current design is verified
`api/client.ts` SHALL provide `getVerification(projectId)` calling `GET /api/projects/{id}/verification` and returning `{ revision_number: number | null, report: VerificationReport | null, stale: boolean }`. A `useVerification` hook SHALL fetch it on mount and again whenever the current revision number changes or the number of finished runs changes, ignoring responses that were superseded by a newer request, and keep the last good value when a request fails. `TopBar` SHALL show a verification chip after the revision label, only when a revision exists: the pill for the report's verdict when `stale` is false, the stale pill (with the report's revision) when `stale` is true, and the "Not verified" pill when `report` is `null`. The chip SHALL sit in a `role="status"` element so a change is announced politely.

#### Scenario: WEB-FRONTEND-034.S1 — A current report shows its verdict
- **WHEN** the project has revision 6 and the endpoint answers a non-stale report with verdict `PASS`
- **THEN** the top bar shows "Rev.06" followed by the "Pass" pill inside a `role="status"` element

#### Scenario: WEB-FRONTEND-034.S2 — A newer revision turns the chip stale
- **WHEN** the endpoint first answers a `PASS` report for revision 6 and, after the current revision becomes 7, answers `stale: true` with a report whose `revision_number` is 6
- **THEN** the chip changes from "Pass" to "Stale" with "Rev.06" struck through, and the endpoint was requested again exactly because the revision number changed

#### Scenario: WEB-FRONTEND-034.S3 — No report and no revision
- **WHEN** a project has a revision but the endpoint answers `report: null`, and when a project has no revision
- **THEN** the first shows "Not verified" and the second shows no chip and makes no request

#### Scenario: WEB-FRONTEND-034.S4 — A run ending refreshes the chip, failures keep the last value
- **WHEN** a run finishes (the finished-run count changes) and the endpoint then answers with verdict `INCONCLUSIVE`, and a later refresh request fails with a network error
- **THEN** the chip shows "Inconclusive" after the first refresh, and still shows "Inconclusive" after the failed one, with no new alert shown

### Requirement: WEB-FRONTEND-035 — Verdict display meets the accessibility rules
Every verdict, check-status and stale indicator SHALL carry an SVG shape icon and a text label (WEB-FRONTEND-015), the icons SHALL be `aria-hidden`, and no emoji SHALL be used. The struck-through revision in the stale pill SHALL be exposed to assistive technology as text that says it is out of date (the visible word "Stale" is part of the same accessible name). Verdict strings SHALL come from the i18n catalog, so a catalog override changes them.

#### Scenario: WEB-FRONTEND-035.S1 — Pills are never colour-only and use the catalog
- **WHEN** the verdict pill renders for every verdict and the stale and not-verified variants, once with the default catalog and once after `setCatalog` replaced the "verdict.PASS" and "verdict.stale" strings
- **THEN** each pill has an `svg` with `aria-hidden="true"` and non-empty text, and the replaced strings appear in the second render
