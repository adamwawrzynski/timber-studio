## Why
Phase 4.1 of `docs/design/implementation-plan.md` (screen 23). Requirements, References and Settings are opened by separate top-bar buttons; there is no single menu and no way to take the model out of the app.

## What Changes
- A `⋯` menu in the top bar listing: Trace and audit log, Run Inspector, Compare revisions, Requirements, References, Parts list, Shortcuts, Settings. An item appears only when its handler exists (hidden, never disabled), so it can land before Trace/Inspector/History.
- Keyboard-operable menu (menu button pattern: Enter/Space/ArrowDown opens, arrows/Home/End move, Esc closes and returns focus).
- Export button: GLB from the existing `model.glb` endpoint. STEP/BREP and documents are not offered. Exporting a revision that is not verified PASS names the file with a "-concept" suffix and shows "Concept — not fully verified".
- Requirements/References/Settings stay reachable from the menu; the existing top-bar buttons are kept (no removal in this change).
- No backend change.

## Capabilities
### Modified Capabilities
- `web-frontend`: ADDED requirements WEB-FRONTEND-160..163.

## Impact
`web/src/menu/` (new), `TopBar.tsx` (menu slot), `App.tsx` (builds the item list from handlers), `i18n/en.ts`. Seam: items are data (`{id,label,onSelect}`); `add-history-compare` and `add-trace-and-inspector` supply their handlers in App; until then those items are absent.
