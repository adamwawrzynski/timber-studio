## 1. Pure helpers (WEB-FRONTEND-120.S2-S4, 121.S1, 122.S1-S2, 125.S1)

- [x] 1.1 Failing tests then `viewport/cameraMath.ts` (`mouseButtonsFor`, `fitCamera`, `focusCamera`, `viewPose`, `zoomDistance`), `viewport/measure.ts` (`distanceMm`, `partGapMm`), `viewport/explode.ts` (`explodeOffsets`), `viewport/shortcuts.ts` (`shortcutAction`)

## 2. Components (WEB-FRONTEND-120.S1, 121, 122.S3, 123, 124)

- [x] 2.1 `CameraRig` (imperative API via ref), `Toolbar`, `ViewControls`, `ExplodeSlider`, extended `SelectionCard` with failing tests first
- [x] 2.2 Wire into `Viewport` (tool mode, appearance, explode, isolate/hide, measure readout, double-click focus, hint), `PartsScene` / `GlbScene` get `explode`, `hiddenIds`, `wireframe`

## 3. Keyboard (WEB-FRONTEND-125.S2-S4, 120 keyboard measure)

- [x] 3.1 Failing tests then global shortcuts, `ShortcutsHelp` overlay with persisted disable switch, focused-viewport arrows / `+` `-` / Tab part walk, keyboard measure

## 4. Verify

- [x] 4.1 `pnpm test`, `pnpm typecheck`, `pnpm lint`, no hex outside tokens, requirement coverage clean
