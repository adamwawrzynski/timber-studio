## MODIFIED Requirements

### Requirement: WEB-FRONTEND-001 — App shell layout
The web app SHALL render a two-pane workspace: a 56 px top bar, a 440 px chat pane on the left and a live 3D viewport filling the rest. It MUST NOT render any other permanent panel (no inspector, timeline, status bar or rail). The top bar SHALL show the product logo, the project name, the tabs Design / Assembly / Analysis and the current revision label. Design and Assembly SHALL be selectable (WEB-FRONTEND-190); Analysis SHALL be shown as unavailable.

#### Scenario: WEB-FRONTEND-001.S1 — Two-pane workspace
- **WHEN** the app renders with a loaded project
- **THEN** it exposes exactly these landmarks: a banner (top bar), a region named "Design chat" and a main region containing the 3D viewport
- **AND** the layout uses the tokens `--topbar-height: 56px` and `--chat-width: 440px`

#### Scenario: WEB-FRONTEND-001.S2 — Unavailable tab
- **WHEN** the top bar renders
- **THEN** the Design tab is selected (`aria-selected="true"`)
- **AND** the Analysis tab is `aria-disabled="true"` and activating it changes nothing

## ADDED Requirements

### Requirement: WEB-FRONTEND-190 — The Assembly tab switches the workspace view
Activating the Assembly tab SHALL select it (`aria-selected`) and show the assembly dock over the viewport; activating Design SHALL select it and remove the dock. The chat stays the same chat and stays mounted. Opening another project returns to Design. The plan is loaded with `GET /revisions/{n}/assembly` for the displayed revision only while the tab is selected; a failed load SHALL show an alert in the dock and leave the viewport usable.

#### Scenario: WEB-FRONTEND-190.S1 — Tab selection shows and hides the dock
- **WHEN** the Assembly tab and then the Design tab are activated
- **THEN** after the first the Assembly tab is selected, Design is not, and the dock is shown; after the second the dock is gone

#### Scenario: WEB-FRONTEND-190.S2 — Load failure
- **WHEN** the assembly request fails
- **THEN** the dock shows an alert and the viewport still shows all parts

### Requirement: WEB-FRONTEND-191 — The scrubber walks the steps
The dock SHALL show "Step N of M", Previous, Play / Pause and Next buttons (Previous disabled at step 1, Next at the last step) and a row of step markers, each exposing its status as an icon (shape) and text label, not colour alone. Play advances one step about every 1.5 s and stops at the last step. The viewport SHALL show the parts of steps up to the current one and hide the others; the current step's part is the one that moves. With `prefers-reduced-motion` the current part is shown at its final pose at once; otherwise it slides in along the step's direction in about 600 ms.

#### Scenario: WEB-FRONTEND-191.S1 — Next and Previous change the visible parts
- **WHEN** a three-step plan is shown and Next is activated once
- **THEN** the label reads "Step 2 of 3", Previous is enabled, and the viewport receives the third part's id among its hidden parts

#### Scenario: WEB-FRONTEND-191.S2 — Reduced motion jumps
- **WHEN** `prefers-reduced-motion` is set and a step is selected
- **THEN** the viewport receives no slide offset for the moving part

#### Scenario: WEB-FRONTEND-191.S3 — The moving part is offset against its direction
- **WHEN** motion is allowed and a step with direction `[0, -1, 0]` and travel `1000` has just been selected
- **THEN** the viewport receives an offset of `[0, 1000, 0]` mm for that part, ending at `[0, 0, 0]`

### Requirement: WEB-FRONTEND-192 — The step card says what moves, with what, and what was proven
The card SHALL show the part id and name, the joints and tools of the step (text), and the check outcome: for `clear` "No collision found at N sampled positions along the path"; for `blocked` "Path blocked by P-xxx"; for `inconclusive` "Not proven within the supported motion model" plus the reason. It SHALL NOT say a part cannot be assembled.

#### Scenario: WEB-FRONTEND-192.S1 — Outcomes are worded honestly
- **WHEN** steps with status `clear` (11 samples), `blocked` (by `P-001`) and `inconclusive` are shown in turn
- **THEN** the card reads "No collision found at 11 sampled positions along the path", "Path blocked by P-001" and "Not proven within the supported motion model" respectively
