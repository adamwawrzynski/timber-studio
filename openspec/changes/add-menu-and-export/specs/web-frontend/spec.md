## ADDED Requirements

### Requirement: WEB-FRONTEND-160 — The ⋯ menu lists only what exists
The top bar SHALL show a `⋯` button (`aria-haspopup="menu"`, `aria-expanded`, accessible name "More") that opens a menu with the items Trace and audit log, Run Inspector, Compare revisions, Requirements, References, Parts list, Shortcuts and Settings, in that order. An item SHALL be rendered only when the app supplies its handler; unavailable items are hidden, never disabled. Selecting an item calls its handler and closes the menu. "Trace and audit log" opens the Trace (WEB-FRONTEND-170) of the latest run; the Trace is the audit log of that run. With no handlers the button SHALL not be rendered.

#### Scenario: WEB-FRONTEND-160.S1 — Items follow the handlers
- **WHEN** the menu is opened with handlers for Requirements and Settings only
- **THEN** exactly "Requirements" and "Settings" are listed (as `role="menuitem"`), no item is `disabled`

#### Scenario: WEB-FRONTEND-160.S2 — Selecting calls the handler and closes
- **WHEN** "Requirements" is activated
- **THEN** its handler is called once and the menu is closed

#### Scenario: WEB-FRONTEND-160.S3 — No handlers, no button
- **WHEN** the top bar renders without any menu handler
- **THEN** there is no `⋯` button

### Requirement: WEB-FRONTEND-161 — The menu is keyboard operable
Enter, Space or ArrowDown on the button SHALL open the menu and focus its first item; ArrowUp/ArrowDown/Home/End move between items (wrapping), Enter/Space activates, `Esc` closes and returns focus to the button and SHALL NOT also clear the part selection (as WEB-FRONTEND-062 and 070), Tab closes it. A press outside closes it.

#### Scenario: WEB-FRONTEND-161.S1 — Arrow navigation and Esc
- **WHEN** the button is focused, ArrowDown, ArrowDown and then Esc are pressed
- **THEN** the second item had focus, the menu is closed and the button has focus

#### Scenario: WEB-FRONTEND-161.S2 — Outside press closes
- **WHEN** the menu is open and the user presses outside it
- **THEN** it closes and `aria-expanded` is `false`

### Requirement: WEB-FRONTEND-162 — Export downloads the GLB
An **Export** button SHALL be shown when a project has a current revision. It SHALL download the current revision's GLB from `GET /api/projects/{id}/revisions/{n}/model.glb` as `<project-name>-rev-NN.glb`. STEP/BREP and document export SHALL NOT be offered. When the endpoint answers 503 or fails, a `role="alert"` message next to the Export button SHALL explain that the model is not available and nothing is downloaded; this concerns the Export action only, the viewport keeps its silent box fallback (WEB-FRONTEND-111).

#### Scenario: WEB-FRONTEND-162.S1 — GLB is fetched and offered for download
- **WHEN** Export is activated for Rev.03 of project "Bookcase"
- **THEN** the model URL of Rev.03 is requested once and a file named `Bookcase-rev-03.glb` is offered for download

#### Scenario: WEB-FRONTEND-162.S2 — Unavailable model is reported
- **WHEN** the endpoint answers 503
- **THEN** a `role="alert"` message is shown and no download starts

### Requirement: WEB-FRONTEND-163 — Unverified exports are marked as concepts
When the current revision's verification report is missing, stale or has a verdict other than `PASS`, Export SHALL show "Concept — not fully verified" next to the button and name the file `<project-name>-rev-NN-concept.glb`. A fresh `PASS` report SHALL give the plain name and no note.

#### Scenario: WEB-FRONTEND-163.S1 — Concept suffix and note
- **WHEN** the current revision has verdict `REPAIR`
- **THEN** the note "Concept — not fully verified" is visible and the file name ends with `-concept.glb`

#### Scenario: WEB-FRONTEND-163.S2 — Verified export is plain
- **WHEN** the current revision has a non-stale `PASS` report
- **THEN** no note is shown and the file name has no suffix
