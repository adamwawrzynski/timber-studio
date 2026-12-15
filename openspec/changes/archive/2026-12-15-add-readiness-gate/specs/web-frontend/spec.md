## MODIFIED Requirements

### Requirement: WEB-FRONTEND-009 — Viewport rendering of parts
The viewport SHALL render the current revision's parts, in the fallback renderer according to their `kind` (box, cylinder, tapered leg; WEB-FRONTEND-110 draws the revision's GLB in their place when it is available): millimetres converted to scene metres (÷1000), y up, `position_mm` as the shape centre, `rotation_deg` converted to radians, colour from `color`. With no parts it SHALL show an empty-state text, unless a question preview is being drawn (WEB-FRONTEND-081). On `revision.created` the app SHALL fetch `GET /api/projects/{id}/revisions/{number}` and replace the displayed parts only once the fetch succeeds, so the scene is never empty between revisions.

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

### Requirement: WEB-FRONTEND-080 — A waiting question is shown as a card and answered there
While a step named `ask_user` of a run is `running`, the chat SHALL show a question card for that run (`role="group"`, labelled by the question; `aria-live="polite"` announcement "The agent has a question"): the question text, one button per option (≥ 44 px), a free-text field with a "Send answer" button that is disabled while the field is blank, and a "Propose it yourself" button that answers with the reserved text `__skip__` (READINESS-003). Choosing an option, sending text or skipping SHALL call `POST /api/runs/{id}/answer`, disable the card while the request is pending, and keep it visible until the step finishes; a failed request SHALL show a `role="alert"` message inside the card and re-enable it. The card SHALL not be rendered for a finished step or when the run is no longer running. `api/client.ts` SHALL provide `answerQuestion(runId, answer)`.

#### Scenario: WEB-FRONTEND-080.S1 — Options and text answer the question
- **WHEN** a running `ask_user` step with the question "Oak or pine?" and options "Oak", "Pine" is shown, and the user chooses "Oak"; and in another card types "ash" and sends
- **THEN** `answerQuestion` is called with the run id and "Oak", and with "ash", and the buttons are disabled while pending

#### Scenario: WEB-FRONTEND-080.S2 — Blank text cannot be sent, failures stay on the card
- **WHEN** the field is empty or only spaces, and later a send fails with status 409
- **THEN** "Send answer" is disabled in the first case, and after the failure a `role="alert"` message shows and the card is usable again

#### Scenario: WEB-FRONTEND-080.S3 — Only a running question shows a card
- **WHEN** the same `ask_user` step is finished, and when a different step is running
- **THEN** no question card is rendered

#### Scenario: WEB-FRONTEND-080.S4 — Propose it yourself skips the questions
- **WHEN** a running question card is shown and the user presses "Propose it yourself"
- **THEN** `answerQuestion` is called with the run id and `__skip__`, and the card is disabled while the request is pending

## ADDED Requirements

### Requirement: WEB-FRONTEND-081 — A question preview is drawn as a ghost in the viewport
While an `ask_user` step is `running` and its `input.preview` holds valid parts, the viewport SHALL draw them as non-interactive translucent parts with dashed edges next to the current model (which stays as it is, whether it is drawn from the GLB or from the parts JSON), and the card SHALL say that the preview is shown in the model. While a preview is drawn the empty-state text of WEB-FRONTEND-009 SHALL NOT be shown, so a question asked before any part exists still shows its ghost. While the History diff overlay is shown (WEB-FRONTEND-153) the preview SHALL NOT be drawn and SHALL reappear when the overlay closes with the question still open. Parts of the preview that do not validate SHALL be dropped. When the step finishes, or the run is no longer running, the preview SHALL disappear. A preview SHALL NOT change the revision list, the parts list or the selection; because the ghosts are not in the Parts panel (WEB-FRONTEND-070), the question text SHALL remain the accessible description of what is shown.

#### Scenario: WEB-FRONTEND-081.S1 — The preview is shown while the question is open
- **WHEN** a running `ask_user` step carries a preview of two parts and the current model has one part
- **THEN** the viewport scene holds the one part plus two ghost parts, and the question card shows the preview note

#### Scenario: WEB-FRONTEND-081.S2 — The preview disappears with the question
- **WHEN** the same step finishes
- **THEN** the viewport holds only the current model's part and no preview note is rendered

#### Scenario: WEB-FRONTEND-081.S3 — An empty model still shows the ghost, a diff overlay hides it
- **WHEN** a running question carries a preview and the model has no parts; and later a History diff overlay is shown
- **THEN** the ghost parts are drawn and the empty-state text is not; with the overlay shown no ghost is drawn
