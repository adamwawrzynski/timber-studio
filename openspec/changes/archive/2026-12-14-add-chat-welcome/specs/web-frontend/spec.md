## ADDED Requirements

### Requirement: WEB-FRONTEND-040 — Welcome block in an empty chat
While the loaded project has no messages and no runs, the chat SHALL show, after the conversation list, a region labelled "Getting started" containing the sentence "Describe what you want to build.", one line stating what the assistant does in this version ("I design furniture from box-shaped boards, in millimetres, and check the design as I go. Photos and links aren't supported yet.") and three example prompts as buttons. The region MUST NOT be shown before the project has loaded, and MUST disappear as soon as the transcript has an item.

#### Scenario: WEB-FRONTEND-040.S1 — Empty chat shows the welcome
- **WHEN** the project has loaded with no messages and no runs
- **THEN** a region named "Getting started" shows "Describe what you want to build.", the capability line with "Photos and links aren't supported yet." and exactly three example buttons

#### Scenario: WEB-FRONTEND-040.S2 — Welcome disappears with the first message
- **WHEN** the project has a stored message, or the user sends the first message
- **THEN** the "Getting started" region is not in the document

### Requirement: WEB-FRONTEND-041 — Examples prefill the composer
Activating an example button SHALL replace the composer text with that example's prompt and move focus to the composer input. It MUST NOT send the message, and it MUST work while the composer is disabled by the no-key state of WEB-FRONTEND-011 (the example only fills the field).

#### Scenario: WEB-FRONTEND-041.S1 — Example fills the composer without sending
- **WHEN** the user activates the example "Design a small desk, 120 × 60 cm."
- **THEN** the composer input contains that text and has focus, and no run has been started

#### Scenario: WEB-FRONTEND-041.S2 — Welcome and no-key callout together
- **WHEN** `/api/config` reports a live provider without a key and the chat is empty
- **THEN** the no-key callout and the "Getting started" region are both shown, and activating an example still fills the composer

### Requirement: WEB-FRONTEND-042 — Composer placeholder follows the chat state
The composer placeholder SHALL be "Describe the furniture you want to build…" while the chat is empty and "Describe a change…" once it has any item.

#### Scenario: WEB-FRONTEND-042.S1 — Placeholder changes after the first message
- **WHEN** the chat is empty, and then the first message is sent
- **THEN** the composer placeholder is "Describe the furniture you want to build…" first and "Describe a change…" afterwards

### Requirement: WEB-FRONTEND-043 — Welcome accessibility
Example buttons SHALL be real `button` elements with a minimum size of 44 px in height, shown in a list, and keyboard operable; their text MUST come from the message catalog like every other user-visible string.

#### Scenario: WEB-FRONTEND-043.S1 — Buttons are reachable and large enough
- **WHEN** the welcome is shown
- **THEN** the three examples are buttons inside a list that can be reached with Tab, and the stylesheet gives `.welcome__chip` a `min-height` of 44 px

## MODIFIED Requirements

### Requirement: WEB-FRONTEND-009 — Viewport rendering of parts
The viewport SHALL render the current revision's parts as boxes: millimetres converted to scene metres (÷1000), y up, `position_mm` as the box centre, `rotation_deg` converted to radians, colour from `color`. With no parts it SHALL show an empty-state text. On `revision.created` the app SHALL fetch `GET /api/projects/{id}/revisions/{number}` and replace the displayed parts only once the fetch succeeds, so the scene is never empty between revisions.

#### Scenario: WEB-FRONTEND-009.S1 — Part to mesh mapping
- **WHEN** a part has `size_mm [600, 18, 300]`, `position_mm [0, 450, 0]`, `rotation_deg [0, 90, 0]` and colour `#B98A4E`
- **THEN** the mesh has size `[0.6, 0.018, 0.3]`, position `[0, 0.45, 0]`, rotation `[0, π/2, 0]` and that colour

#### Scenario: WEB-FRONTEND-009.S2 — Scene content and empty state
- **WHEN** the viewport receives three parts, and later an empty list
- **THEN** the scene graph contains three meshes, and then the empty-state text "Your model will appear here as the agent works." is shown

#### Scenario: WEB-FRONTEND-009.S3 — Revision swap keeps the scene populated
- **WHEN** `revision.created` arrives while parts of revision 1 are displayed
- **THEN** revision 1 stays displayed until the revision 2 request resolves, then revision 2's parts replace it, and a failed request keeps revision 1 and shows an alert
