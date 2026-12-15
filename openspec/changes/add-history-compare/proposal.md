## Why
Phase 3.3 of `docs/design/implementation-plan.md` (screen 25). The revision popover can compare a revision with the current one only as counts. The user cannot see what changed in 3D, choose any two revisions, or restore from a full list.

## What Changes
- A History panel replaces the chat (as Requirements/References do), with "← Back to chat"; the viewport stays live.
- Revision list (status verdict, summary, run link) with picking of A and B.
- 3D overlay of A↔B in the viewport: Added / Removed / Modified differ by outline pattern (solid / dashed / dotted) plus `--diff-*` colour.
- "What changed" card: counts, part ids, the verdict of B's report, number of preserved requirements.
- Restore from the panel (reuses WEB-FRONTEND-063 behaviour).
- The popover's "Open full history" link (WEB-FRONTEND-061) is wired to this panel.
- Decision: **"Side by side" mode is left out** (not drawn in the mockups; the overlay covers the need). Recorded in the plan.
- No backend change: uses diff, verification and restore endpoints of BACKEND-API-040/041, VERIFY-012.

## Capabilities
### Modified Capabilities
- `web-frontend`: ADDED requirements WEB-FRONTEND-150..155.

## Impact
`web/src/history/` (new), small additions in `web/src/viewport/` (optional `diffOverlay` prop), `App.tsx` panel kind `history`, `tokens.css` (`--diff-*` if absent), `i18n/en.ts`. Seam with the sibling changes: App gets a new panel kind `history` and passes `onOpenHistory` to the revision popover; `add-menu-and-export` shows "Compare revisions" only when that handler exists.
