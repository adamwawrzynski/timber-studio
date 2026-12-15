## MODIFIED Requirements

### Requirement: WEB-FRONTEND-010 — Part selection and context chip
While the Select tool is active (the default; WEB-FRONTEND-120), clicking a part SHALL select it, outline it with the selection style and show a card with its name, id in monospace, material and dimensions. Clicking empty space (Select tool) or pressing Escape SHALL clear the selection (Escape first closes the help overlay, then cancels a pending Measure pick, as in WEB-FRONTEND-120); clicks are not selections in the Orbit, Pan and Measure tools. A selected part SHALL appear in the composer as a removable chip `@P-001 Name`, and the text sent for the next message SHALL be prefixed with `@P-001 `. A selection whose part is absent from a newer revision MUST be cleared.

#### Scenario: WEB-FRONTEND-010.S1 — Click selects, click away clears
- **WHEN** the user clicks the mesh of part `P-002` and then empty space
- **THEN** the selection card shows its name, `P-002`, material and size in mm, and afterwards no card is shown

#### Scenario: WEB-FRONTEND-010.S2 — Selection becomes message context
- **WHEN** part `P-001` named "Shelf" is selected and the user sends "make it thicker"
- **THEN** the composer shows the chip "@P-001 Shelf" and the request body message is "@P-001 make it thicker"

#### Scenario: WEB-FRONTEND-010.S3 — Selection pruned on new revision
- **WHEN** the selected part is not present in the next revision
- **THEN** the selection and the chip are cleared

## ADDED Requirements

### Requirement: WEB-FRONTEND-120 — Floating toolbar with Select, Orbit, Pan, Fit and Measure
The viewport SHALL show a floating toolbar (a `role="toolbar"` named "Viewport tools") with the toggle buttons Select, Orbit, Pan and Measure (`aria-pressed`, exactly one active, Select by default) and the action button Fit. Select: click selects, left-drag orbits. Orbit: left-drag orbits and a click does not change the selection. Pan: left-drag pans. Right-drag always pans and the wheel always zooms. Fit SHALL frame all parts (the selected part when one is selected). Measure SHALL let the user pick two points on parts and show the distance in millimetres between them; with the keyboard the user picks two parts (Tab / Shift+Tab with the viewport focused) and the readout shows the gap between their bounding boxes in millimetres (Tab keeps its WEB-FRONTEND-125 meaning of moving the selection; the readout compares the previously selected part with the newly selected one). Measure picks by click only in the Measure tool; in the other tools clicks never pick points. Escape acts on the innermost thing open: the help overlay, else a pending Measure pick, else the selection.

#### Scenario: WEB-FRONTEND-120.S1 — Toolbar modes
- **WHEN** the viewport renders and the user activates Pan, and then Fit
- **THEN** the toolbar has five named buttons, Pan has `aria-pressed="true"` and Select `"false"`, and Fit is not a toggle and calls the camera rig's fit

#### Scenario: WEB-FRONTEND-120.S2 — Mouse mapping per mode
- **WHEN** the mouse-button mapping is computed for Select, Orbit, Pan and Measure
- **THEN** left is rotate for Select and Orbit, pan for Pan and nothing for Measure; middle is zoom and right is pan in every mode

#### Scenario: WEB-FRONTEND-120.S3 — Fit frames the parts
- **WHEN** the fit camera is computed for parts spanning a known bounding box
- **THEN** the target is the box centre and the distance keeps the whole box inside the vertical field of view, and no parts gives a default framing

#### Scenario: WEB-FRONTEND-120.S4 — Measure distance
- **WHEN** two points (in metres) are picked, and separately two parts are picked by id
- **THEN** the point distance is shown in mm (rounded to 0.1), and the part gap is the minimum distance between their axis-aligned bounding boxes in mm (0 when they touch or overlap)

### Requirement: WEB-FRONTEND-121 — Right-hand view controls
The viewport SHALL show on its right a view cube offering six views (front, back, left, right, top, bottom; each also a button with an accessible name), zoom in and zoom out buttons and an appearance toggle (shaded / wireframe, `aria-pressed`). A parts-list toggle SHALL be shown only when the app supplies a handler for it.

#### Scenario: WEB-FRONTEND-121.S1 — Views and zoom
- **WHEN** the user activates the "Top view" button and "Zoom in"
- **THEN** the camera rig is asked for the top view and for a zoom step, and the zoom step reduces the camera distance to the target by a fixed ratio but not below a minimum

#### Scenario: WEB-FRONTEND-121.S2 — Appearance toggle
- **WHEN** the user activates the appearance toggle
- **THEN** it has `aria-pressed="true"` and the scene draws wireframe materials; activating it again restores shaded

#### Scenario: WEB-FRONTEND-121.S3 — Parts-list toggle is absent until supplied
- **WHEN** the viewport renders without a parts-list handler, and then with one
- **THEN** the toggle is absent first, then present and calls the handler

### Requirement: WEB-FRONTEND-122 — Assembled to Exploded slider
The viewport SHALL show a slider at the bottom (labelled "Assembled / Exploded", range 0 to 1) that moves each part (box or GLB node) away from the assembly centre (the centre of the parts' bounding box) along the vector from that centre to the part's own centre, proportionally to the slider value. At 0 every part MUST be exactly where the assembled model puts it. Under `prefers-reduced-motion` the slider moves in fixed steps (0.25) instead of continuously. The value is announced as text (`aria-valuetext`).

#### Scenario: WEB-FRONTEND-122.S1 — Zero equals assembled
- **WHEN** the explode offsets are computed with factor 0, and boxes are drawn with factor 0
- **THEN** every offset is exactly `[0, 0, 0]` and every mesh position equals the assembled position

#### Scenario: WEB-FRONTEND-122.S2 — Offsets follow the vector from the centre
- **WHEN** the offsets are computed with factor 0.5 for parts at known positions
- **THEN** each part's offset is its position minus the assembly centre, scaled by the factor, and a part at the centre does not move

#### Scenario: WEB-FRONTEND-122.S3 — Reduced motion steps
- **WHEN** the slider renders with and without `prefers-reduced-motion`
- **THEN** its `step` is 0.25 with reduced motion and 0.01 otherwise, and its `aria-valuetext` reads "Assembled" at 0 and "Exploded 50%" at 0.5

### Requirement: WEB-FRONTEND-123 — Selected-part card with Isolate and Lock
The selected-part card SHALL show name, id, material and dimensions (WEB-FRONTEND-010), the "Ask about this" button (WEB-FRONTEND-020), an Isolate toggle (`aria-pressed`) that hides every other part until toggled off or the selection ends, and a Lock toggle only when the app supplies a lock handler (the handler receives the part id; the pressed state follows a `locked` flag supplied by the app). Buttons are at least 44 px high.

#### Scenario: WEB-FRONTEND-123.S1 — Isolate hides the others
- **WHEN** the user activates Isolate on the selected part `P-002`, and activates it again
- **THEN** the scene draws only `P-002` first, and all parts again afterwards

#### Scenario: WEB-FRONTEND-123.S2 — Lock is a supplied slot
- **WHEN** the card renders without a lock handler, and then with one for a locked part
- **THEN** no Lock button is shown first; then "Lock" is shown pressed and activating it calls the handler with the part id

### Requirement: WEB-FRONTEND-124 — Controls hint and double-click focus
The viewport SHALL show the hint "Drag to orbit · right-drag to pan · scroll to zoom · double-click a part to focus". Double-clicking a part SHALL move the camera to frame that part (target = its centre).

#### Scenario: WEB-FRONTEND-124.S1 — Hint text
- **WHEN** the viewport renders
- **THEN** the hint contains the four gestures including "double-click a part to focus"

#### Scenario: WEB-FRONTEND-124.S2 — Double-click focuses the part
- **WHEN** the user double-clicks the mesh of part `P-002`
- **THEN** the camera rig is asked to focus part `P-002`, and the camera target for a part is the part's centre in metres

### Requirement: WEB-FRONTEND-125 — Keyboard equivalents and shortcut help
Every pointer action of the viewport SHALL have a keyboard path. Global shortcuts: `V` select tool, `F` fit (selected part if any), `I` isolate selected, `H` hide the selected part (a second press shows all hidden parts), `L` lock selected (only when a lock handler exists), `1`-`6` views (front, back, left, right, top, bottom), `Esc` close the overlay, else cancel a pending Measure pick, else clear the selection, `?` open the shortcut help. Shortcuts MUST be ignored while focus is in a text field. With the viewport region focused, arrows orbit, Shift+arrows pan, `+` and `-` zoom, and Tab / Shift+Tab move the selection to the next / previous part (leaving the region after the last / before the first part). The help overlay SHALL list the shortcuts and offer a switch to disable them (persisted in `localStorage`; `?` and `Esc` keep working so the switch can be turned back on).

#### Scenario: WEB-FRONTEND-125.S1 — Shortcut mapping
- **WHEN** shortcut actions are resolved for `v`, `f`, `i`, `h`, `l`, `3`, `Escape`, `?` and an unmapped key
- **THEN** they map to select-tool, fit, isolate, hide, lock, view 3 (left), clear, help, and nothing, respectively; and `l` maps to nothing when no lock handler exists

#### Scenario: WEB-FRONTEND-125.S2 — Ignored in text fields
- **WHEN** a letter shortcut key is pressed while a textarea has focus
- **THEN** nothing happens

#### Scenario: WEB-FRONTEND-125.S3 — Help overlay can disable shortcuts
- **WHEN** the user presses `?`, switches shortcuts off, closes the overlay with `Esc` and presses `F`
- **THEN** the overlay lists the shortcuts, the choice is stored, and `F` no longer fits; pressing `?` still opens the overlay

#### Scenario: WEB-FRONTEND-125.S4 — Keyboard navigation of the focused viewport
- **WHEN** the viewport region is focused and the user presses ArrowRight, Shift+ArrowLeft, `+`, and Tab twice
- **THEN** the rig is asked to orbit, pan and zoom accordingly, and the selection moves to the first and then the second part
