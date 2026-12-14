## Why

`add-web-frontend` left the selected-part card without the "Ask about this" action that `docs/design/v2-ui-reference.md` lists for it, and the architecture diagram (`openspec/specs/web-frontend/architecture.md`, "Known gaps") flagged dead and duplicated code in `web/`.

## What Changes

- Selection card gets an "Ask about this" button that prefills the composer with a short question about the part and focuses it. The chip already carries the `@P-xxx` context, so nothing is sent automatically.
- Cleanup with no behaviour change: delete the unused `useCurrentRevision` hook and the unused `summarizeOutput` / duplicate `MAX_ATTEMPTS`; the WEB-FRONTEND-009.S3 test now exercises the real code (`useProject.reportRun` + the viewport alert) instead of the dead hook.

Not in this change: Isolate and Lock on the selection card (need part locks from the backend), any other viewport control.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `web-frontend`: adds WEB-FRONTEND-020 (Ask about this). No existing requirement text changes.

## Impact

- `web/src`: `viewport/SelectionCard.tsx`, `viewport/Viewport.tsx`, `App.tsx`, `components/Chat/{Chat.tsx,Composer.tsx}`, `i18n/en.ts`; deleted `viewport/useCurrentRevision.ts(+test)`, `summarizeOutput` in `state/runReducer.ts`; `components/Chat/states/ReconnectingBanner.tsx` imports `MAX_ATTEMPTS` from `state/useRunStream.ts`.
