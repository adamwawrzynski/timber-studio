## MODIFIED Requirements

### Requirement: WEB-FRONTEND-009 — Viewport rendering of parts
The viewport SHALL render the current revision's parts according to their `kind` (box, cylinder, tapered leg): millimetres converted to scene metres (÷1000), y up, `position_mm` as the shape centre, `rotation_deg` converted to radians, colour from `color`. With no parts it SHALL show an empty-state text. On `revision.created` the app SHALL fetch `GET /api/projects/{id}/revisions/{number}` and replace the displayed parts only once the fetch succeeds, so the scene is never empty between revisions.

#### Scenario: WEB-FRONTEND-009.S1 — Part to mesh mapping
- **WHEN** a part has `size_mm [600, 18, 300]`, `position_mm [0, 450, 0]`, `rotation_deg [0, 90, 0]` and colour `#B98A4E`
- **THEN** the mesh has size `[0.6, 0.018, 0.3]`, position `[0, 0.45, 0]`, rotation `[0, π/2, 0]` and that colour

#### Scenario: WEB-FRONTEND-009.S2 — Scene content and empty state
- **WHEN** the viewport receives three parts, and later an empty list
- **THEN** the scene graph contains three meshes, and then the empty-state text "Your model will appear here as the agent works." is shown

#### Scenario: WEB-FRONTEND-009.S3 — Revision swap keeps the scene populated
- **WHEN** `revision.created` arrives while parts of revision 1 are displayed
- **THEN** revision 1 stays displayed until the revision 2 request resolves, then revision 2's parts replace it, and a failed request keeps revision 1 and shows an alert

#### Scenario: WEB-FRONTEND-009.S4 — Kinds map to shapes
- **WHEN** `partToMesh` maps a `cylinder` part and a `tapered_leg` part with `taper_ratio 0.5`, and a part without `kind` extras
- **THEN** the specs carry `kind` "cylinder" and "tapered_leg" with the same size, position and rotation mapping as boxes, the tapered one with `taper` 0.5, and the plain part has `taper` 1

## ADDED Requirements

### Requirement: WEB-FRONTEND-080 — A waiting question is shown as a card and answered there
While a step named `ask_user` of a run is `running`, the chat SHALL show a question card for that run (`role="group"`, labelled by the question; `aria-live="polite"` announcement "The agent has a question"): the question text, one button per option (≥ 44 px) and a free-text field with a "Send answer" button that is disabled while the field is blank. Choosing an option or sending text SHALL call `POST /api/runs/{id}/answer`, disable the card while the request is pending, and keep it visible until the step finishes; a failed request SHALL show a `role="alert"` message inside the card and re-enable it. The card SHALL not be rendered for a finished step or when the run is no longer running. `api/client.ts` SHALL provide `answerQuestion(runId, answer)`.

#### Scenario: WEB-FRONTEND-080.S1 — Options and text answer the question
- **WHEN** a running `ask_user` step with the question "Oak or pine?" and options "Oak", "Pine" is shown, and the user chooses "Oak"; and in another card types "ash" and sends
- **THEN** `answerQuestion` is called with the run id and "Oak", and with "ash", and the buttons are disabled while pending

#### Scenario: WEB-FRONTEND-080.S2 — Blank text cannot be sent, failures stay on the card
- **WHEN** the field is empty or only spaces, and later a send fails with status 409
- **THEN** "Send answer" is disabled in the first case, and after the failure a `role="alert"` message shows and the card is usable again

#### Scenario: WEB-FRONTEND-080.S3 — Only a running question shows a card
- **WHEN** the same `ask_user` step is finished, and when a different step is running
- **THEN** no question card is rendered
