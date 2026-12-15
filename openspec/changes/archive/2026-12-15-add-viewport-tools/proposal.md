## Why

UI plan Phase 2.1: the v2 main view (screen 17) has a floating toolbar, right-hand view controls, an Assembled <-> Exploded slider, an extended selected-part card, a controls hint with double-click focus, and keyboard equivalents for every pointer action. The viewport currently offers only orbit and a selection card.

## What Changes

- Floating toolbar: Select / Orbit / Pan / Fit / Measure (Measure: distance between two picked points in mm; keyboard path: gap between two parts picked with the keyboard).
- Right-hand controls: view cube (six views), zoom in/out, appearance toggle (shaded / wireframe); the parts-list toggle renders only when the app supplies a handler (the panel lands in Phase 5.1).
- Exploded slider (0 = assembled exactly); offsets along the vector from the assembly centre to each part; discrete steps under reduced motion.
- Selected-part card: adds Isolate and Lock (Lock only when the app supplies a handler; the `locked` flag lands in Phase 5.1).
- Hint text and double-click focus.
- Keyboard: `V F I H L 1-6 Esc ?`, arrows/Shift+arrows/`+`/`-` when the viewport is focused, Tab/Shift+Tab walks the parts; help overlay with a switch that disables shortcuts.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `web-frontend`: viewport tools (WEB-FRONTEND-120..125)

## Impact

`web/src/viewport/**` (new `Toolbar.tsx`, `ViewControls.tsx`, `ExplodeSlider.tsx`, `ShortcutsHelp.tsx`, `cameraMath.ts`, `explode.ts`, `measure.ts`, `shortcuts.ts`, `CameraRig.tsx`), `Viewport.tsx`, `PartsScene.tsx`, `GlbScene.tsx`, `SelectionCard.tsx`, `viewport.css`, `i18n/en.ts` (additive keys). Camera moves jump (no easing), which satisfies `prefers-reduced-motion`.
