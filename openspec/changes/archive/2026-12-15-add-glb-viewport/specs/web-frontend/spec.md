## MODIFIED Requirements

### Requirement: WEB-FRONTEND-009 — Viewport rendering of parts
The viewport SHALL render the current revision's parts as boxes (the fallback renderer; WEB-FRONTEND-110 draws the revision's GLB in their place when it is available): millimetres converted to scene metres (÷1000), y up, `position_mm` as the box centre, `rotation_deg` converted to radians, colour from `color`. With no parts it SHALL show an empty-state text. On `revision.created` the app SHALL fetch `GET /api/projects/{id}/revisions/{number}` and replace the displayed parts only once the fetch succeeds, so the scene is never empty between revisions.

#### Scenario: WEB-FRONTEND-009.S1 — Part to mesh mapping
- **WHEN** a part has `size_mm [600, 18, 300]`, `position_mm [0, 450, 0]`, `rotation_deg [0, 90, 0]` and colour `#B98A4E`
- **THEN** the mesh has size `[0.6, 0.018, 0.3]`, position `[0, 0.45, 0]`, rotation `[0, π/2, 0]` and that colour

#### Scenario: WEB-FRONTEND-009.S2 — Scene content and empty state
- **WHEN** the viewport receives three parts, and later an empty list
- **THEN** the scene graph contains three meshes, and then the empty-state text "Your model will appear here as the agent works." is shown

#### Scenario: WEB-FRONTEND-009.S3 — Revision swap keeps the scene populated
- **WHEN** `revision.created` arrives while parts of revision 1 are displayed
- **THEN** revision 1 stays displayed until the revision 2 request resolves, then revision 2's parts replace it, and a failed request keeps revision 1 and shows an alert

## ADDED Requirements

### Requirement: WEB-FRONTEND-110 — The viewport draws the revision's GLB and maps nodes to parts
For the displayed revision the viewport SHALL request `GET /api/projects/{project_id}/revisions/{number}/model.glb`, parse it as glTF binary and draw it; each top-level node's name is a `part_id`. Clicking a node SHALL select the part with that id (the same `P-xxx` as the parts JSON), hovering SHALL outline it with the hover style (`--hover`, 1 px) and the selected part SHALL be outlined with the selection style (`--sel`), clicking empty space clears the selection as before.

#### Scenario: WEB-FRONTEND-110.S1 — A backend GLB parses into part-named nodes
- **WHEN** the GLB produced by the backend for three parts (`P-001`..`P-003`) is parsed by the model loader
- **THEN** the loaded scene has three top-level nodes named `P-001`, `P-002`, `P-003`, each holding a mesh

#### Scenario: WEB-FRONTEND-110.S2 — Clicking a GLB node selects its part
- **WHEN** the user clicks the node `P-002` of a GLB scene
- **THEN** `onSelect` is called with `P-002`, and clicking empty space calls `onClear`

#### Scenario: WEB-FRONTEND-110.S3 — Hover and selection outlines
- **WHEN** the pointer enters node `P-001` while `P-003` is selected
- **THEN** `P-001` carries a hover outline, `P-003` carries a selection outline, and no other node is outlined; leaving `P-001` removes its hover outline

### Requirement: WEB-FRONTEND-111 — The boxes renderer is the fallback
While a revision's GLB is loading, and when the endpoint answers 503 or the GLB cannot be fetched or parsed, the viewport SHALL draw the revision's parts as boxes (WEB-FRONTEND-009). A GLB failure MUST NOT show an alert or an error callout, and MUST NOT change selection behaviour: boxes are selected by the same part ids. When the GLB becomes ready it replaces the boxes of that revision.

#### Scenario: WEB-FRONTEND-111.S1 — 503 falls back to boxes silently
- **WHEN** the model request for the displayed revision answers 503
- **THEN** one mesh per part is drawn as a box, clicking one selects its `part_id`, and no `role="alert"` element is shown

#### Scenario: WEB-FRONTEND-111.S2 — Boxes while loading, GLB when ready
- **WHEN** the model request is still pending, and later resolves with a GLB scene
- **THEN** boxes are drawn first and the GLB scene replaces them once it is ready

### Requirement: WEB-FRONTEND-112 — Models are cached per project and revision number
A revision's GLB is immutable, so the model loader SHALL fetch it at most once per `(project id, revision number)` and reuse the parsed scene (each use clones it, so highlight and opacity never leak into the cache). A failed or unavailable (503) load MUST NOT be cached, so a later request tries again.

#### Scenario: WEB-FRONTEND-112.S1 — One fetch per revision
- **WHEN** the same `(project, revision)` is loaded twice, and then another revision is loaded
- **THEN** the first pair issues one request and the other revision a second request

#### Scenario: WEB-FRONTEND-112.S2 — Failures are retried
- **WHEN** a load answers 503 and the same `(project, revision)` is loaded again
- **THEN** a second request is issued

### Requirement: WEB-FRONTEND-113 — The revision cross-fade works with GLB layers
When the displayed revision changes, the outgoing and incoming layers SHALL each draw as GLB (or boxes when that layer's GLB is unavailable), the outgoing layer non-interactive with opacity falling and the incoming layer's opacity rising, using the viewport's revision cross-fade (opacity transition over 300 ms between the outgoing and incoming layer); with `prefers-reduced-motion` the layers swap at once.

#### Scenario: WEB-FRONTEND-113.S1 — Opacity follows the transition
- **WHEN** a GLB scene is drawn with opacity 0.4 and then with opacity 1
- **THEN** its materials are transparent with opacity 0.4 and then opaque again, and a non-interactive scene ignores clicks
