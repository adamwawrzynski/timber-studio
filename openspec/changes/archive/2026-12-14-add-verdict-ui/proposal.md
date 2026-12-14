## Why

`add-verification-gate` makes the harness decide whether a design is verified: after a run that changed the design, a `verify_design` check step carries a
`VerificationReport` (verdict `PASS` / `REPAIR` / `INCONCLUSIVE`, per-check statuses) and `GET /api/projects/{id}/verification` says whether the latest report is
stale. Today the web app would show that step as an ordinary line (`output.summary` text plus raw JSON in the drawer), so the user could not see at a glance whether
a design is verified, needs repair, is inconclusive, or has a result that no longer applies to the current revision. `final-plan.md` §15 ("a design without the
required analysis is a concept, not verified") and `docs/design/v2-ui-reference.md` ("Verification and revisions": the `Rev.06 ✓ checks` entry, six statuses, shape plus
label plus colour) call for exactly this. The user asked for the verdict to be shown in this slice.

## What Changes

- A typed reader for the report in a step's output (`parseVerificationReport`), tolerant: anything that is not a valid report is ignored and the step renders as before.
- A **verdict pill** (shape icon + text label + colour, never colour alone) for `PASS` ("Pass"), `REPAIR` ("Needs repair"), `INCONCLUSIVE` ("Inconclusive") and the
  stale variant ("Stale", clock icon, previous revision struck through), using the existing `--status-*` tokens and the missing `.status--inconclusive` /
  `.status--stale` classes. Strings through the i18n catalog.
- The step line of a finished `verify_design` step (whether run by the gate or called by the agent) shows the pill next to the existing summary; a run that repaired
  shows `Needs repair` and then `Pass` on its two check lines, in event order, each as the historical fact it was.
- The step drawer shows the report's checks (check id, per-check status with its own shape, message, part ids, "required" marker) instead of only raw JSON.
- A **verification chip** in the top bar, fed by `GET /api/projects/{id}/verification`: the current design's verdict (`Pass`, `Needs repair`, `Inconclusive`),
  `Stale` once a newer revision exists, and `Not verified` when a revision exists but no report does. It is re-read when the current revision changes and when a run ends.
- `docs/design/event-contract.md` gets the typed report shape (the `output` of `verify_design`) and the endpoint response in the web contract.

Out of scope (not drafted): the full `Rev.06 ✓ 3 of 4 checks` popover with revision list and Compare/Restore, the Analysis tab, a first-class `unverified` run status,
the Trace swimlane for the gate, any retry or "re-verify" action, per-part highlighting of failing parts in the viewport.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `web-frontend`: adds WEB-FRONTEND-030..035 (report reader, verdict pill, step line, drawer checks, top-bar chip, accessibility). No existing requirement text changes; the step line
  and drawer keep their WEB-FRONTEND-006 / 007 behaviour for every step that is not a valid verification report.

## Impact

- `web/src` only: `api/{types.ts,client.ts}`, new `verification/{report.ts,VerdictPill.tsx,ChecksList.tsx,useVerification.ts,verdict.css}`, `components/Chat/{StepLine.tsx,Chat.css}`,
  `components/{StepDrawer.tsx,TopBar.tsx,TopBar.css}`, `App.tsx`, `i18n/en.ts`, tests beside each.
- Depends on `add-verification-gate` (the report shape and `/verification` endpoint) for the real app; the web tests use fixtures and a fake API, so the web groups can be built in parallel with the backend.
- No backend change, no new event type, no new dependency (icons from the installed `lucide-react`).
- No ADR: no earlier decision is superseded; a first-class "unverified" status is still a deliberate follow-up.
