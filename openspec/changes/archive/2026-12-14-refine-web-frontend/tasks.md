## 1. Ask about this (WEB-FRONTEND-020)

- [x] 1.1 Test (RED) `[WEB-FRONTEND-020.S1]` in `App.test.tsx` (the Viewport stub gets an "Ask about this" button wired to `onAsk`); plain test in `viewport/selection.test.tsx` that the card button calls `onAsk`
- [x] 1.2 Impl: `selection.askPrefill` string; `SelectionCard`/`Viewport` optional `onAsk`; `ComposerProps.draft`; `Composer` applies a new draft and focuses the input; `App` wires them

## 2. Cleanup (no behaviour change)

- [x] 2.1 Move the WEB-FRONTEND-009.S3 test onto `useProject.reportRun` + the viewport alert; delete `useCurrentRevision.ts` and its test
- [x] 2.2 Delete `summarizeOutput` (+ its test) from `state/runReducer.ts`; `format.ts` `summarize` is the only copy
- [x] 2.3 One `MAX_ATTEMPTS` (exported by `state/useRunStream.ts`, imported by `ReconnectingBanner`)

## 3. Verify

- [x] 3.1 vitest, `tsc --noEmit`, eslint, `vite build`, `scripts/check_requirement_coverage.py`, `openspec validate refine-web-frontend --strict`
