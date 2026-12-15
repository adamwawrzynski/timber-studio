## ADDED Requirements

### Requirement: WEB-FRONTEND-070 — The Parts panel is the accessible equivalent of the 3D scene
A "Parts" button over the viewport SHALL toggle a Parts panel (not a permanent panel; `aria-expanded`; `Esc` closes it and that `Esc` SHALL NOT also clear the part selection, WEB-FRONTEND-010). The panel SHALL list the current revision's parts, one row each with name, mono id, kind, material, a status line (the failing required checks that name the part in the current non-stale report, as text with a status shape; "No issues found" otherwise), a visibility toggle and a lock toggle (both buttons with `aria-pressed`, ≥ 44 px, labelled with the part name). Rows SHALL be a single tab stop with arrow-key (Up/Down, Home/End) navigation; activating a row or moving to it SHALL select that part exactly like clicking it in the scene, and a part selected in the scene SHALL be marked current in the list. Hiding a part SHALL remove it from the viewport without changing the revision; the lock toggle SHALL call the lock endpoint and, on success, adopt the returned revision through the same `adoptRevision` as a restore (WEB-FRONTEND-063); a failure SHALL show a `role="alert"` message and leave the toggle unchanged.

#### Scenario: WEB-FRONTEND-070.S1 — Rows show the parts and stay in sync with the selection
- **WHEN** the panel opens for a revision of three parts and the user selects the second row, and later a part is selected in the scene
- **THEN** each row shows name, id, kind and material, selecting the row selects that part id for the viewport and composer, and the scene-selected part's row has `aria-current="true"`

#### Scenario: WEB-FRONTEND-070.S2 — Keyboard navigation
- **WHEN** focus is on the first row and ArrowDown, End, ArrowUp and Home are pressed
- **THEN** focus moves to the second, last, second and first row, only the focused row is in the tab order, and Enter selects the focused part

#### Scenario: WEB-FRONTEND-070.S3 — A failing check marks its part
- **WHEN** the current report has a failing required `part_interference` check naming `P-002`, and a stale report names `P-003`
- **THEN** the `P-002` row shows the check id with a failure shape and label, the other rows show "No issues found", and stale reports mark no row

#### Scenario: WEB-FRONTEND-070.S4 — Visibility toggle hides without changing the revision
- **WHEN** the visibility toggle of `P-001` is pressed
- **THEN** `aria-pressed` flips, the viewport receives the parts without `P-001`, and the revision number and the other rows are unchanged

#### Scenario: WEB-FRONTEND-070.S5 — Lock toggle uses the endpoint and surfaces failures
- **WHEN** the lock toggle of `P-002` is pressed and the backend answers a new revision with that part locked, and again when the request fails with 409
- **THEN** `lockPart(projectId, "P-002", true)` was called, the new revision is adopted and the toggle is pressed; after the failure a `role="alert"` message shows and the toggle is not pressed

### Requirement: WEB-FRONTEND-071 — Locked parts are visible in the scene and on the selection card
`partToMesh` SHALL expose `locked` for a part; `PartsScene` SHALL draw a locked part with a dashed outline in the `--lock` colour (`sceneTheme.lock`, value of the `--lock` token `#5C5347`) and a padlock marker, selection and hover styling still applying. The selection card SHALL show a "Locked" label with a padlock shape for a locked part and a Lock / Unlock button (wired to the same endpoint as the panel) when a handler is supplied. `tokens.css` SHALL define `--lock: #5C5347`.

#### Scenario: WEB-FRONTEND-071.S1 — Mesh spec and token carry the lock
- **WHEN** a locked and an unlocked part are mapped with `partToMesh`, and `tokens.css` and `sceneTheme` are read
- **THEN** the mesh specs have `locked` true and false, `tokens.css` defines `--lock` as `#5C5347` and `sceneTheme.lock` equals it

#### Scenario: WEB-FRONTEND-071.S2 — The selection card offers Lock and Unlock
- **WHEN** the card renders for an unlocked part and for a locked part with a toggle handler
- **THEN** the first has a "Lock" button, the second shows the text "Locked" with an `svg` and an "Unlock" button, and activating each calls the handler with the opposite state

### Requirement: WEB-FRONTEND-072 — A lock is suggested when the user says parts must stay
After a user message that contains at least one `@P-xxx` mention of an unlocked part of the current revision together with a keep phrase (`keep`, `leave`, `don't move`, `do not move`, `don't change`, `unchanged`, `fixed`), the composer area SHALL show, once the message was sent, the suggestion "Lock P-010, P-011? [Lock] [No]". **Lock** SHALL lock the named parts (one lock request per part), **No** SHALL dismiss the suggestion for that message, and a message without such a mention and phrase SHALL show no suggestion. The suggestion SHALL be a region with a text equivalent (not colour alone) and be dismissed when the project changes. (Shortcut: the phrase list is English only, like the rest of the catalog.)

#### Scenario: WEB-FRONTEND-072.S1 — Detection of the keep phrase and the mentioned parts
- **WHEN** the detector reads "move the top shelf up, keep @P-010 and @P-011 where they are", "move @P-010 up" and "keep the legs" against a revision where `P-011` is already locked
- **THEN** it returns `["P-010"]`, `[]` and `[]`

#### Scenario: WEB-FRONTEND-072.S2 — Lock and No
- **WHEN** the suggestion for `P-010` and `P-012` is shown and Lock is pressed, and for another message No is pressed
- **THEN** `lockPart` is called once for each part and the suggestion disappears; after No the suggestion disappears and `lockPart` is not called
