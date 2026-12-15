## Why
Phases 4.2 and 4.3 of `docs/design/implementation-plan.md` (screens 19 and v1 Inspector). The run card and drawer already carry "View trace", "Open in Trace" and "Run Inspector" slots (WEB-FRONTEND-132, 143) with no views behind them. Users cannot audit what a run did, and developers cannot see raw I/O, cost or latency.

## What Changes
- **Trace**: a single view built only from the event log of one run (no static diagram), as swimlanes You · Agent decisions · Tools · Skills · Verification gate · Project revisions, with a text-list equivalent for screen readers. Selecting an event opens the step drawer; revision events link to History when a handler exists. It is a pure function of the events, so a live run and the same run after reload render identically.
- **Run Inspector** (Developer): event tree (left) and detail (right: input/output in mono, large JSON collapsed, copy id), filter All / Model / Tools / Errors, cost and token totals from `run.finished.usage`, per-step latency.
- **Redaction**: secret-looking values are shown as "redacted" with a padlock; API keys never reach the DOM.
- Both open in place of the chat like other panels, with "← Back to chat". The run-card "View trace" link, the drawer's "Open in Trace" / "Run Inspector" shortcuts are wired. Entry from the `⋯` menu is supplied by `add-menu-and-export` (handlers exist here).
- No backend change.

## Capabilities
### Modified Capabilities
- `web-frontend`: ADDED requirements WEB-FRONTEND-170..176.

## Impact
`web/src/trace/` and `web/src/inspector/` (new; `redact.ts` shared), `App.tsx` panel kinds `trace` and `inspector` and the handlers for WEB-FRONTEND-132/143, `i18n/en.ts`. Seam: `onOpenHistory(revisionNumber)` is optional; revision events link only when it is supplied.
