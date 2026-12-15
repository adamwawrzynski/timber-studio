## Why

UI plan Phases 2.2 and 2.3 (screens 17, 18): the chat needs a header with the autonomy mode, a "Related" slot, a visible Stop with live status, run cards that collapse completed phases and carry an icon legend, an honest end-of-run outcome ("Verified" only if the gate said so), and the step drawer must explain a step (Why from the recorded decision, code/diff, skill excerpt) and offer shortcuts (Show in 3D, Open in Trace, Run Inspector).

## What Changes

- Chat header shows the autonomy mode as read-only text; a "Related" strip renders only when the app supplies requirement/reference counts and handlers (Phase 5 not built yet, so the app passes none).
- Stop: visible while a run is active, announces "Stopping..." in a `role="status"` region after activation.
- Run card: footer with icon legend (skill, tool, code, check, plan, ask) and a "View trace" link only when a handler is supplied (Phase 4); completed phases collapse to one line (status, icons of used kinds, one-sentence summary); failed and current phases stay expanded.
- Run outcome line under the agent's summary: "Verified" only when the run's latest gate report is PASS; explicit "Strength analysis was not run" line when a revision was produced and no strength check was evaluated.
- Step drawer: "Why" from the recorded decision (hidden when none), Code and Diff sections for `code` steps, skill excerpt for `skill` steps, Raw as before; shortcut buttons "Show in 3D" (selects the first part among `parts_changed` / referenced parts that exists), "Open in Trace" and "Run Inspector" (each shown only when its handler is supplied).

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `web-frontend`: chat header, run controls, run card, outcome, step drawer (WEB-FRONTEND-130..136, 140..143)

## Impact

`web/src/components/Chat/**` (Chat, Composer, RunCard, new `RunOutcome.tsx`, `RunLegend.tsx`, `Related.tsx`), `web/src/components/StepDrawer.tsx`, `App.tsx` (passes decisions and `onShowIn3D`), `i18n/en.ts` (additive keys), CSS. Depends on `add-run-phases-and-decisions` (decisions, phases, revision links).
