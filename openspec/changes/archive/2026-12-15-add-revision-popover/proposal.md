## Why

UI v2 Phase 3.2 (`docs/design/implementation-plan.md`, `v2-ui-reference.md` "Verification and revisions", screen 23): the verification chip in the top bar is a passive status. The v2 design hides checks and revisions behind one button, `Rev.06 ✓ 3 of 4 checks`, that opens a popover with the checks (six statuses), the revision list with Compare and Restore, and a link to the full history. The backend contract comes from `add-revision-history-api` (restore, diff, per-revision verification).

## What Changes

- The top-bar revision label + verification chip become **one button** `Rev.NN <verdict shape> <passed> of <required> checks` (a stale report shows the stale shape and "Stale", no report shows "Not verified").
- The button opens a **popover** (not a dialog, no scrim): the current checks (shape + label per status, message, part ids), the revision list newest first with **Compare** and **Restore**, and an "Open full history" link that is rendered only when a handler is supplied (History/Compare panel, Phase 3.3, is not built).
- **Restore** calls the backend, adopts the new revision as the current one (the project hook gets `adoptRevision`) and closes the popover with a polite announcement; a failure shows `role="alert"` inside the popover.
- **Compare** (revision vs. the current one) expands an inline summary: how many parts were added / removed / modified and the other revision's verdict, from the diff and per-revision verification endpoints.
- Popover accessibility: focus moves in on open, Tab is trapped, `Esc` and outside click close it, focus returns to the button.
- API client additions: `listRevisions`, `restoreRevision`, `getRevisionDiff`, `getRevisionVerification`; types for them.

Out of scope: History + Compare panel and 3D overlay (3.3), requirements-preserved count (5.2).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `web-frontend`: adds WEB-FRONTEND-060..064. WEB-FRONTEND-034 (chip semantics: verdict / stale / not verified, `role="status"`) stays true; the chip is now rendered inside the button.

## Impact

`web/src/revisions/**` (new), `web/src/api/{types.ts,client.ts}`, `web/src/components/TopBar.tsx`/`.css`, `web/src/state/useProject.ts` (one additive method), `web/src/App.tsx`, `web/src/i18n/en.ts`, fixtures and tests. No backend change here, no new dependency (lucide-react icons). No ADR: additive UI.
