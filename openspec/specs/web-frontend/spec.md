# web-frontend Specification

## Purpose
TBD - created by archiving change add-web-frontend. Update Purpose after archive.
## Requirements
### Requirement: WEB-FRONTEND-001 — App shell layout
The web app SHALL render a two-pane workspace: a 56 px top bar, a 440 px chat pane on the left and a live 3D viewport filling the rest. It MUST NOT render any other permanent panel (no inspector, timeline, status bar or rail). The top bar SHALL show the product logo, the project name, the tabs Design / Assembly / Analysis and the current revision label. Assembly and Analysis SHALL be shown as unavailable.

#### Scenario: WEB-FRONTEND-001.S1 — Two-pane workspace
- **WHEN** the app renders with a loaded project
- **THEN** it exposes exactly these landmarks: a banner (top bar), a region named "Design chat" and a main region containing the 3D viewport
- **AND** the layout uses the tokens `--topbar-height: 56px` and `--chat-width: 440px`

#### Scenario: WEB-FRONTEND-001.S2 — Unavailable tabs
- **WHEN** the top bar renders
- **THEN** the Design tab is selected (`aria-selected="true"`)
- **AND** the Assembly and Analysis tabs are `aria-disabled="true"` and activating them changes nothing

### Requirement: WEB-FRONTEND-002 — Project bootstrap
On load the app SHALL obtain a project and MUST NOT show a previous conversation: it MAY reuse the project id stored in `localStorage` only when that project has no messages, otherwise it SHALL create one with `POST /api/projects` and store its id. A stored id that the backend does not know (404) MUST be discarded and replaced by a new project. Opening an existing project (WEB-FRONTEND-051) SHALL load the project, its current revision, its messages and its runs (`GET /api/projects/{id}/runs`, oldest first), fetch `GET /api/runs/{run_id}` for each run, and render them (user messages from the stored messages, run cards from the runs' events).

#### Scenario: WEB-FRONTEND-002.S1 — First visit creates a project
- **WHEN** the app loads and `localStorage` holds no project id
- **THEN** it calls `POST /api/projects`, stores the returned id and shows the new project's name in the top bar

#### Scenario: WEB-FRONTEND-002.S2 — Stored empty project is reused
- **WHEN** the app loads with a stored project id that the backend knows and that project has no messages
- **THEN** it does not create a project and shows that project with an empty chat

#### Scenario: WEB-FRONTEND-002.S3 — Unknown stored project is replaced
- **WHEN** `GET /api/projects/{id}` answers 404 for the stored id
- **THEN** the stored id is removed, a new project is created and stored, and the chat starts empty

#### Scenario: WEB-FRONTEND-002.S4 — Stored project with messages is not restored
- **WHEN** the app loads with a stored project id whose project has messages
- **THEN** it creates a new project and stores its id, and none of the stored messages or run cards is shown

### Requirement: WEB-FRONTEND-003 — Sending a message
The composer SHALL send the user's text with `POST /api/projects/{id}/runs` and then follow the returned run. Whitespace-only input MUST NOT be sent. While the POST is in flight the composer SHALL be disabled; the user message SHALL be appended to the chat only when the POST returns 202. While a run is active the send action SHALL be disabled with a progress label and a Stop action SHALL be available. A 409, 404, 422 or network failure MUST be shown as an alert, MUST NOT add a user message and MUST keep the typed text in the composer.

#### Scenario: WEB-FRONTEND-003.S1 — Submit starts and follows a run
- **WHEN** the user submits "Add a shelf" (Enter, Shift+Enter inserts a newline)
- **THEN** the app posts `{message: "Add a shelf"}` and, once the POST returns 202 with a `run_id`, appends the user message to the chat, clears the composer and subscribes to the events of that run

#### Scenario: WEB-FRONTEND-003.S2 — Empty input is not sent
- **WHEN** the composer contains only whitespace
- **THEN** the send action is disabled and submitting issues no request

#### Scenario: WEB-FRONTEND-003.S3 — Active run locks the composer
- **WHEN** a run is in status `running`
- **THEN** the send action is disabled and labelled "Working…", and a Stop action is enabled

#### Scenario: WEB-FRONTEND-003.S4 — Active-run conflict is reported
- **WHEN** `POST /api/projects/{id}/runs` answers 409
- **THEN** an element with `role="alert"` explains that a run is already active, no user message is added and the typed text stays in the composer

#### Scenario: WEB-FRONTEND-003.S5 — Composer is disabled while the POST is in flight
- **WHEN** the user submits a message and the `POST .../runs` request has not resolved yet
- **THEN** the send action is disabled, no second request can be issued, and no user message has been added to the chat yet

#### Scenario: WEB-FRONTEND-003.S6 — Other failures add nothing
- **WHEN** `POST /api/projects/{id}/runs` answers 404 or 422, or fails with a network error
- **THEN** an element with `role="alert"` shows the error text, no user message is added and the typed text stays in the composer

### Requirement: WEB-FRONTEND-004 — Event stream client with resume
The app SHALL read run events from `GET /api/runs/{run_id}/events` using `fetch` and a Server-Sent Events parser, and SHALL deliver them in order as `AgentEvent` objects. When the stream ends or fails before `run.finished`, the client SHALL resubscribe with `?after=<last seq>` (until the attempt limit of WEB-FRONTEND-012 is reached) and MUST discard any event whose `seq` it has already processed. After `run.finished` the client MUST close the stream and MUST NOT reconnect. When a sequence gap is detected, the client SHALL rebuild the run from `GET /api/runs/{run_id}`.

#### Scenario: WEB-FRONTEND-004.S1 — SSE frames are parsed
- **WHEN** the response body arrives split at arbitrary byte boundaries, with comment lines and `id:`/`event:`/`data:` fields
- **THEN** the client emits one `AgentEvent` per complete frame, in order, and nothing for partial frames or comments

#### Scenario: WEB-FRONTEND-004.S2 — Resume after a dropped stream
- **WHEN** the stream ends after the event with `seq` 5 and no `run.finished` was seen
- **THEN** the client requests `/api/runs/{run_id}/events?after=5` and events with `seq` ≤ 5 that arrive again are ignored

#### Scenario: WEB-FRONTEND-004.S3 — Stream closes on run.finished
- **WHEN** a `run.finished` event is received
- **THEN** the subscription resolves, the connection is closed and no further request is made

#### Scenario: WEB-FRONTEND-004.S4 — Sequence gap triggers resync
- **WHEN** an event arrives with `seq` greater than the last processed `seq` + 1
- **THEN** the client fetches `GET /api/runs/{run_id}` and rebuilds the run view from the returned `events`

### Requirement: WEB-FRONTEND-005 — Run view-model reducer
A pure reducer SHALL fold `AgentEvent`s into a Run view-model holding: status, provider and model, steps (id, kind, name, phase, input, output, error, status, duration), assistant text per message id, created revisions, recorded decisions (`decision.recorded`, WEB-FRONTEND-100), per-step `decisionId` and `revisionId`, usage, last processed `seq`, start and finish timestamps. Events whose `seq` is not greater than the last processed one MUST be ignored. Unknown event types (anything the reducer does not list here) MUST be ignored without throwing.

#### Scenario: WEB-FRONTEND-005.S1 — Step lifecycle
- **WHEN** `step.started` and then `step.finished` (status `error`, error "bad input") arrive for the same `step_id`
- **THEN** the step goes from `running` to `error` and carries the output, error text and `duration_ms`

#### Scenario: WEB-FRONTEND-005.S2 — Assistant text assembly
- **WHEN** `assistant.delta` events for one `message_id` arrive, followed by `assistant.message`
- **THEN** the deltas are concatenated in order while streaming, and the final message text replaces them

#### Scenario: WEB-FRONTEND-005.S3 — Duplicates, gaps and unknown types
- **WHEN** an event with an already processed `seq` arrives, or an event of an unknown type, or an event with a gap
- **THEN** the first two leave the state unchanged and the gap sets `needsResync` without applying the event

#### Scenario: WEB-FRONTEND-005.S4 — Run completion
- **WHEN** `run.finished` arrives with status `budget_exceeded` and usage
- **THEN** the view-model status is `budget_exceeded`, usage is stored and the finish timestamp is set

### Requirement: WEB-FRONTEND-006 — Run card
Each run SHALL appear in the chat as a "Run #N" card, where N is the 1-based position of the run in the project's runs list (`GET /api/projects/{id}/runs`, oldest first); a run started in this session gets the next number. The header SHALL show the run number, a status label and the duration. Every step SHALL be a line (inside its phase group, WEB-FRONTEND-101; the lines of a completed phase are hidden until it is expanded, WEB-FRONTEND-133) showing the tool name in monospace, a short result and its duration, with a status indicator made of a shape icon and a text label. A step with status `error` MUST stay expanded and be announced with `role="alert"`; running steps MUST be announced politely (`aria-live="polite"`). A `revision.created` event SHALL appear as a "Rev.NN saved" line.

#### Scenario: WEB-FRONTEND-006.S1 — Card header and step lines
- **WHEN** a finished run, the first in the project's runs list, has two successful tool steps
- **THEN** the card shows "Run #1", a "completed" status and the run duration, and two lines in event order, each with name, result summary, duration, a status icon and the text "ok"

#### Scenario: WEB-FRONTEND-006.S2 — Errors stay expanded and announced
- **WHEN** a step finishes with status `error` and error text "unknown part P-099"
- **THEN** the line shows the error text inside a `role="alert"` element, and a still-running step shows a spinner and the text "running"

#### Scenario: WEB-FRONTEND-006.S3 — Revision line
- **WHEN** a `revision.created` event with number 6 arrives
- **THEN** the card shows a line "Rev.06 saved" after the step that produced it

### Requirement: WEB-FRONTEND-007 — Step detail drawer
Activating a step line (click or Enter/Space) SHALL open a drawer over the right side of the viewport with the step's name, kind, status, duration, the Input, the Output, the error when present, and a Raw view with the step's events as JSON. Escape or the close button SHALL close the drawer and return focus to the step line that opened it.

#### Scenario: WEB-FRONTEND-007.S1 — Drawer shows step details
- **WHEN** the user activates the line of a finished `add_part` step
- **THEN** a dialog opens showing its input JSON, output JSON, status and duration, and a Raw tab with the `step.started` and `step.finished` events

#### Scenario: WEB-FRONTEND-007.S2 — Drawer closes and restores focus
- **WHEN** the drawer is open and the user presses Escape
- **THEN** the drawer closes and keyboard focus is on the step line that opened it

### Requirement: WEB-FRONTEND-008 — Chat transcript
The chat SHALL show, in order, each stored user message followed by the card of the run it started (matched by the message's `run_id`). Assistant text SHALL come only from run events (`assistant.delta` / `assistant.message` folded by the reducer) and SHALL be shown inside that run's card; stored assistant Messages MUST NOT be rendered. Assistant text SHALL stream into an `aria-live="polite"` region as deltas arrive and be replaced by the final message. When a project with stored runs is opened the app SHALL rebuild run cards from `GET /api/projects/{id}/runs` plus `GET /api/runs/{run_id}` for each listed run (including runs that produced no assistant message), and resume streaming for a run that is still `running`.

#### Scenario: WEB-FRONTEND-008.S1 — Streaming answer
- **WHEN** `assistant.delta` events "Adding " and "a shelf." arrive and then `assistant.message` "Added a shelf."
- **THEN** the chat shows "Adding a shelf." after the second delta and "Added a shelf." after the final message, in the same element

#### Scenario: WEB-FRONTEND-008.S2 — Opening a project with an active run
- **WHEN** a project is opened and its runs list shows the latest run with status `running` whose `GET /api/runs/{run_id}` events end at `seq` 7
- **THEN** its card is rendered from those stored events and the client subscribes with `?after=7`

#### Scenario: WEB-FRONTEND-008.S3 — Stored assistant messages are not rendered twice
- **WHEN** the project's messages contain a user message and an assistant message "Done" for run R, and run R's events contain `assistant.message` "Done"
- **THEN** "Done" appears exactly once, inside run R's card, and the user message appears directly before that card

#### Scenario: WEB-FRONTEND-008.S4 — A run without assistant text is still shown
- **WHEN** the runs list holds a `failed` run that emitted no `assistant.message` and the stored messages hold only its user message
- **THEN** the chat shows the user message followed by a "Run #1" card labelled "failed"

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

### Requirement: WEB-FRONTEND-011 — No-key state
When `GET /api/config` reports `has_key: false` the chat SHALL show an in-chat callout "Live design needs a model key." with a short instruction, SHALL disable the composer and MUST NOT send run requests. The state MUST NOT be a blocking dialog.

#### Scenario: WEB-FRONTEND-011.S1 — Missing key
- **WHEN** the config answer is `{provider: "anthropic", has_key: false}`
- **THEN** the callout is shown inside the chat, the composer send action is disabled and no `POST .../runs` is made

#### Scenario: WEB-FRONTEND-011.S2 — Key present
- **WHEN** the config answer is `{provider: "scripted", has_key: true}` or `{provider: "anthropic", has_key: true}`
- **THEN** no key callout is shown and the composer is enabled

### Requirement: WEB-FRONTEND-012 — Connection-lost state
While the event stream of an unfinished run is dropped the chat SHALL show "Reconnecting…" with "Attempt n of 5", retrying with increasing delays and resuming from the last `seq`. After five failed attempts it SHALL show "Connection lost." with Retry now and Stay offline actions. Retry now SHALL start a new attempt series; Stay offline SHALL dismiss the callout and keep the progress already shown. The state MUST NOT block the page.

#### Scenario: WEB-FRONTEND-012.S1 — Automatic reconnection
- **WHEN** the stream drops and the first retry is pending
- **THEN** an `aria-live="polite"` element shows "Reconnecting…" and "Attempt 1 of 5", and the delay before attempt n+1 is greater than before attempt n

#### Scenario: WEB-FRONTEND-012.S2 — Manual retry after exhaustion
- **WHEN** five attempts have failed
- **THEN** "Connection lost." with Retry now and Stay offline is shown, Retry now resubscribes with `after=<last seq>`, and Stay offline removes the callout while the run card keeps its steps

### Requirement: WEB-FRONTEND-013 — Budget-reached state
When a run finishes with status `budget_exceeded` the chat SHALL show an in-chat callout "Budget reached." stating the number of iterations used and that the latest revision is saved, and SHALL keep that revision in the viewport. A "Stop here" action SHALL dismiss the callout. The composer MUST remain usable.

#### Scenario: WEB-FRONTEND-013.S1 — Budget callout
- **WHEN** `run.finished` with status `budget_exceeded` and `usage.iterations` 8 arrives after `revision.created` number 7
- **THEN** the callout "Budget reached." mentions 8 iterations and "Rev.07", the viewport still shows revision 7, the composer is enabled, and "Stop here" removes the callout

### Requirement: WEB-FRONTEND-014 — Cancel and failure
During a run, the Stop action SHALL call `POST /api/runs/{run_id}/cancel`. A run that ends `cancelled` SHALL be labelled "cancelled" in its card. A run that ends `failed` SHALL show its error text in a `role="alert"` element.

#### Scenario: WEB-FRONTEND-014.S1 — Stop cancels the run
- **WHEN** the user activates Stop on a running run and `run.finished` with status `cancelled` arrives
- **THEN** `POST /api/runs/{run_id}/cancel` was called once, the card shows "cancelled" and the composer is enabled again

#### Scenario: WEB-FRONTEND-014.S2 — Failed run
- **WHEN** `run.finished` arrives with status `failed` and error "provider timeout"
- **THEN** the card shows "failed" and "provider timeout" inside a `role="alert"` element

### Requirement: WEB-FRONTEND-015 — Accessibility and motion
Every interactive element SHALL have an accessible name and a visible focus ring (2 px primary with a 2 px white gap). Icon-only buttons MUST have `aria-label`. Icons MUST be SVG and no emoji SHALL be used. A status MUST be conveyed by shape icon plus text label, never by colour alone. When the user prefers reduced motion, the app MUST NOT animate the viewport (no cross-fade, no auto-rotate, no camera easing) and MUST NOT pulse indicators.

#### Scenario: WEB-FRONTEND-015.S1 — Accessible names and focus ring
- **WHEN** the full app renders with a run containing a failed step
- **THEN** every button, tab and textbox has a non-empty accessible name, and the global focus style in the stylesheet uses `--primary` with a 2 px outline and a 2 px offset

#### Scenario: WEB-FRONTEND-015.S2 — Status badge is not colour-only
- **WHEN** the status badge renders for `running`, `ok`, `error` and `cancelled`
- **THEN** each contains an `svg` and a distinct text label

#### Scenario: WEB-FRONTEND-015.S3 — Reduced motion
- **WHEN** `prefers-reduced-motion: reduce` matches
- **THEN** `useReducedMotion()` returns true, the viewport swaps revisions without a transition and `OrbitControls` damping and auto-rotate are disabled

### Requirement: WEB-FRONTEND-016 — Internationalisation scaffolding
Every user-visible string SHALL come from the message catalog through a `t(key, params)` function; the catalog SHALL be English for now. A missing key MUST render the key itself and warn in development.

#### Scenario: WEB-FRONTEND-016.S1 — Strings come from the catalog
- **WHEN** the app renders with a catalog override that changes `composer.send` to "Wyślij"
- **THEN** the send action shows "Wyślij"

#### Scenario: WEB-FRONTEND-016.S2 — Missing key fallback
- **WHEN** `t("does.not.exist")` is called
- **THEN** it returns "does.not.exist" and logs one development warning

### Requirement: WEB-FRONTEND-017 — Design tokens
`web/src/styles/tokens.css` SHALL define the colour, typography, spacing, radius, shadow and z-index tokens of `design-system/MASTER.md` as CSS custom properties with the exact values given there, plus the layout tokens `--topbar-height` and `--chat-width`. Colour literals MUST NOT appear in other stylesheets or components, except in `src/viewport/sceneTheme.ts` for 3D scene colours.

#### Scenario: WEB-FRONTEND-017.S1 — Tokens match the design system
- **WHEN** `tokens.css` is parsed
- **THEN** it defines `--canvas #F6F2EA`, `--surface #FFFFFF`, `--ink #1F1B16`, `--ink-muted #5C5347`, `--line-control #8A8072`, `--primary #1F5C3F`, `--primary-tint #E3F3EA` and the PASS and FAIL text and tint colours with the values from MASTER.md

#### Scenario: WEB-FRONTEND-017.S2 — No stray colour literals
- **WHEN** all `.css`, `.ts` and `.tsx` files under `web/src` other than `tokens.css`, `sceneTheme.ts` and tests are scanned for hex colour literals
- **THEN** none is found

### Requirement: WEB-FRONTEND-018 — API client
All backend access SHALL go through a typed client under `web/src/api` that uses the relative base path `/api`, sends and receives JSON and exposes TypeScript types mirroring the contract schemas (`Project`, `Part`, `Revision`, `Message`, `RunSummary`, `AgentEvent`). A non-2xx answer MUST raise an `ApiError` carrying the status and the `detail` text, where `detail` is either a string or (FastAPI 422) a list of `{msg}` objects whose messages are joined into one readable string; a network failure MUST raise an `ApiError` with status 0.

#### Scenario: WEB-FRONTEND-018.S1 — Error mapping
- **WHEN** a request answers 404 with `{detail: "project not found"}`, and another fails with a network error
- **THEN** the first raises `ApiError` with status 404 and message "project not found", the second raises `ApiError` with status 0

#### Scenario: WEB-FRONTEND-018.S2 — Validation detail list becomes one message
- **WHEN** a request answers 422 with `{detail: [{msg: "field required"}, {msg: "value is not a valid string"}]}`
- **THEN** it raises `ApiError` with status 422 and message "field required; value is not a valid string"

### Requirement: WEB-FRONTEND-019 — Requirement coverage for Vitest tests
`scripts/check_requirement_coverage.py` SHALL also count a Vitest test as covering an ID when the test's title string, written on the same line as `it(` or `test(` in a file matching `web/src/**/*.test.ts` or `*.test.tsx`, contains the ID in square brackets, for example `it("[WEB-FRONTEND-004.S2] resumes after a dropped stream", …)`. Such tests SHALL be reported with the node id `<file>::<title>` and follow the same exactly-one rule as pytest tests. Titles without a bracketed ID and files outside the pattern MUST be ignored.

#### Scenario: WEB-FRONTEND-019.S1 — Tagged Vitest test is counted
- **WHEN** a `.test.tsx` file under `web/src` contains `it("[WEB-FRONTEND-004.S2] resumes", () => {})`
- **THEN** `find_all_tested_ids()` maps `WEB-FRONTEND-004.S2` to exactly that one test

#### Scenario: WEB-FRONTEND-019.S2 — Untagged tests and other files are ignored
- **WHEN** a `.test.tsx` file has `it("renders", …)` and a non-test `.ts` file contains `[WEB-FRONTEND-004.S2]` in a string
- **THEN** neither contributes to any ID

### Requirement: WEB-FRONTEND-020 — Ask about the selected part
The selected-part card SHALL offer an "Ask about this" button. Activating it SHALL replace the composer text with "Tell me about this part." and move focus to the composer input. It MUST NOT send the message; the part context chip of WEB-FRONTEND-010 still prefixes the text when the user sends it.

#### Scenario: WEB-FRONTEND-020.S1 — Ask about this prefills the composer
- **WHEN** a part is selected and the user activates "Ask about this" on its card
- **THEN** the composer input contains "Tell me about this part." and has focus, and no run has been started

### Requirement: WEB-FRONTEND-030 — A verification report is read from a step output, tolerantly
`web/src/verification/report.ts` SHALL export `parseVerificationReport(output)` which returns a typed `VerificationReport` when `output` is an object with a numeric `revision_number`, a string `summary`, a `verdict` of `PASS`, `REPAIR` or `INCONCLUSIVE`, a boolean `stale` and a `checks` array whose every item has a string `check_id`, a `status` of `PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE` or `STALE`, a boolean `required`, a string `message` and a string array `part_ids`; otherwise (including `null` and any other shape) it SHALL return `null` and never throw. `isVerificationStep(step)` SHALL be true only for a step named `verify_design` whose status is `ok` and whose output parses, whatever its `kind`. Unknown extra fields (for example `details`) SHALL be ignored.

#### Scenario: WEB-FRONTEND-030.S1 — A valid report parses, extra fields are ignored
- **WHEN** an output with verdict `REPAIR`, two checks (one carrying `details`) and an extra top-level field is parsed
- **THEN** the typed report is returned with the verdict, the two checks in order, and no `details` on the typed checks

#### Scenario: WEB-FRONTEND-030.S2 — Anything that is not a report is null
- **WHEN** `null`, `{}`, an output with `verdict: "FAIL"`, one with a check whose `status` is `"OK"`, and one whose `checks` is not an array are parsed
- **THEN** every call returns `null` and none throws

#### Scenario: WEB-FRONTEND-030.S3 — Only successful verify_design steps with a report count
- **WHEN** `isVerificationStep` is applied to a `kind="check"` and to a `kind="tool"` step named `verify_design` with a valid report, to an `error` step of that name, to a step named `add_part` and to a `verify_design` step whose output is not a report
- **THEN** it is true for the first two and false for the other three

### Requirement: WEB-FRONTEND-031 — The verdict pill conveys the verdict by shape, label and colour
`VerdictPill` SHALL render a verdict as an SVG shape icon, a text label from the i18n catalog and a tone class, so that colour is never the only carrier: `PASS` is a check-circle with the label "Pass" in the pass tone, `REPAIR` an octagon-cross with "Needs repair" in the fail tone, `INCONCLUSIVE` a question-mark circle with "Inconclusive" in a new `status--inconclusive` tone, and the stale variant a clock with "Stale" and the report's revision shown struck through (for example "Rev.04") in a new `status--stale` tone; a "Not verified" variant (dashed circle, `status--not-evaluated` tone) SHALL exist for a design without a report. The two new tone classes SHALL use the existing `--status-inconclusive-*` and `--status-stale-*` tokens. Per-check statuses SHALL be rendered by the same shape-plus-label rule, one distinct shape per status.

#### Scenario: WEB-FRONTEND-031.S1 — Each verdict has its own shape and label
- **WHEN** the pill renders for `PASS`, `REPAIR` and `INCONCLUSIVE`
- **THEN** each contains an `svg` and the text "Pass", "Needs repair" and "Inconclusive" respectively, and the three tone classes differ

#### Scenario: WEB-FRONTEND-031.S2 — The stale and not-verified variants
- **WHEN** the pill renders as stale for a report of revision 4, and as not verified
- **THEN** the stale pill shows a clock `svg`, the text "Stale" and "Rev.04" inside a struck-through element (`<s>`), the other shows a dashed-circle `svg` and "Not verified", and neither uses the pass tone

#### Scenario: WEB-FRONTEND-031.S3 — Tone classes are backed by the design tokens
- **WHEN** the stylesheet text is inspected
- **THEN** `.status--inconclusive` uses `--status-inconclusive-text` and `--status-inconclusive-tint`, and `.status--stale` uses `--status-stale-text` and `--status-stale-tint`, both of which are defined in `tokens.css`

### Requirement: WEB-FRONTEND-032 — A finished verification step shows its verdict on its step line
For a step satisfying `isVerificationStep`, `StepLine` SHALL show the verdict pill between the short result and the existing status badge; the short result (`output.summary`), the duration, the status badge, the click and keyboard behaviour that open the drawer, and every other step line SHALL stay unchanged. A running verification step SHALL show only the running indicator (no pill). A step that finished with status `error` SHALL keep the existing expanded, `role="alert"` error and no pill. When one run holds several verification steps (a `REPAIR` that was repaired and a later `PASS`), each line SHALL show the verdict of its own report, in event order; a line is never relabelled when a newer revision appears.

#### Scenario: WEB-FRONTEND-032.S1 — The pill appears next to the summary
- **WHEN** a run card renders a finished `verify_design` check step whose report has verdict `PASS` and summary "PASS - 4 of 4 required checks passed"
- **THEN** its line shows that summary, the pill "Pass" and the status text "ok", and activating the line still opens the drawer

#### Scenario: WEB-FRONTEND-032.S2 — Repair then pass in one run
- **WHEN** a run card renders two verification steps, the first with verdict `REPAIR` and the second with verdict `PASS` for a later revision
- **THEN** the card shows two lines in that order, "Needs repair" on the first and "Pass" on the second, and the first is not marked stale

#### Scenario: WEB-FRONTEND-032.S3 — Running, errored and ordinary steps have no pill
- **WHEN** the card renders a running `verify_design` step, a `verify_design` step that finished with status `error` and error text "RuntimeError", and a finished `add_part` step
- **THEN** none of the three lines contains a verdict pill, the errored line shows its error inside a `role="alert"` element, and the running line shows the text "running"

### Requirement: WEB-FRONTEND-033 — The step drawer lists the checks of a verification report
For a step satisfying `isVerificationStep`, the drawer's Details tab SHALL show, after the existing status and duration, the report's revision ("Rev.NN"), the verdict pill, the summary and an ordered list with one item per check: the check id in monospace, its status as shape plus label, the text "required" when `required` is true, its message and, when not empty, its part ids. The existing Input and Output JSON and the Raw tab SHALL remain. For any other step the drawer SHALL show no check list or verdict pill (the sections of WEB-FRONTEND-140..143 apply under their own conditions).

#### Scenario: WEB-FRONTEND-033.S1 — Checks are listed in report order
- **WHEN** the drawer opens for a verification step whose report has four checks (`schema_validity` PASS, `geometry_validity` PASS, `part_interference` FAIL with parts `P-004` and `P-002`, `external_dimensions` NOT_EVALUATED with `required` false)
- **THEN** the dialog lists the four checks in that order, each with its id and a status shape and label, marks the first three "required", shows the failing check's message and `P-004`, `P-002`, and shows "Rev.NN" of the report with the "Needs repair" pill

#### Scenario: WEB-FRONTEND-033.S2 — Other steps keep the old drawer
- **WHEN** the drawer opens for a finished `add_part` step
- **THEN** no check list or verdict pill is rendered and the Input and Output JSON are shown as before

### Requirement: WEB-FRONTEND-034 — The top bar shows whether the current design is verified
`api/client.ts` SHALL provide `getVerification(projectId)` calling `GET /api/projects/{id}/verification` and returning `{ revision_number: number | null, report: VerificationReport | null, stale: boolean }`. A `useVerification` hook SHALL fetch it on mount and again whenever the current revision number changes or the number of finished runs changes, ignoring responses that were superseded by a newer request, and keep the last good value when a request fails. `TopBar` SHALL show a verification chip inside the revision button (WEB-FRONTEND-060), only when a revision exists: the pill for the report's verdict when `stale` is false, the stale pill (with the report's revision) when `stale` is true, and the "Not verified" pill when `report` is `null`. The revision button (WEB-FRONTEND-060) SHALL sit inside a `role="status"` element so a change is announced politely.

#### Scenario: WEB-FRONTEND-034.S1 — A current report shows its verdict
- **WHEN** the project has revision 6 and the endpoint answers a non-stale report with verdict `PASS`
- **THEN** the top bar shows, inside a `role="status"` element, the revision button with "Rev.06" followed by the "Pass" pill

#### Scenario: WEB-FRONTEND-034.S2 — A newer revision turns the chip stale
- **WHEN** the endpoint first answers a `PASS` report for revision 6 and, after the current revision becomes 7, answers `stale: true` with a report whose `revision_number` is 6
- **THEN** the chip changes from "Pass" to "Stale" with "Rev.06" struck through, and the endpoint was requested again exactly because the revision number changed

#### Scenario: WEB-FRONTEND-034.S3 — No report and no revision
- **WHEN** a project has a revision but the endpoint answers `report: null`, and when a project has no revision
- **THEN** the first shows "Not verified" and the second shows no chip and makes no request

#### Scenario: WEB-FRONTEND-034.S4 — A run ending refreshes the chip, failures keep the last value
- **WHEN** a run finishes (the finished-run count changes) and the endpoint then answers with verdict `INCONCLUSIVE`, and a later refresh request fails with a network error
- **THEN** the chip shows "Inconclusive" after the first refresh, and still shows "Inconclusive" after the failed one, with no new alert shown

### Requirement: WEB-FRONTEND-035 — Verdict display meets the accessibility rules
Every verdict, check-status and stale indicator SHALL carry an SVG shape icon and a text label (WEB-FRONTEND-015), the icons SHALL be `aria-hidden`, and no emoji SHALL be used. The struck-through revision in the stale pill SHALL be exposed to assistive technology as text that says it is out of date (the visible word "Stale" is part of the same accessible name). Verdict strings SHALL come from the i18n catalog, so a catalog override changes them.

#### Scenario: WEB-FRONTEND-035.S1 — Pills are never colour-only and use the catalog
- **WHEN** the verdict pill renders for every verdict and the stale and not-verified variants, once with the default catalog and once after `setCatalog` replaced the "verdict.PASS" and "verdict.stale" strings
- **THEN** each pill has an `svg` with `aria-hidden="true"` and non-empty text, and the replaced strings appear in the second render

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

### Requirement: WEB-FRONTEND-050 — Project menu
The top bar SHALL show the project name as a button (`aria-haspopup="menu"`, `aria-expanded`) that opens a menu named "Projects". The menu SHALL list a "New project" item first and then every project returned by `GET /api/projects`, in the order returned (newest activity first), each with its name, its last activity as relative time (for example "3 hours ago") and its message count ("No messages", "1 message", "2 messages"); the current project carries `aria-current="true"`. The menu SHALL open with Enter or Space on the button, move focus between its items with ArrowDown and ArrowUp (wrapping) and Home/End, and close on Escape, on a pointer press outside it, or when focus leaves it; closing by Escape or by choosing an item returns focus to the button. Every item SHALL be at least 44 px high. When the list request fails the menu SHALL still open and show only the current project and "New project".

#### Scenario: WEB-FRONTEND-050.S1 — Menu lists new project, then the projects
- **WHEN** the user opens the menu and `GET /api/projects` returns two projects, the second being the current one, updated 3 hours ago with 2 messages
- **THEN** the items are "New project" followed by the two projects in the returned order, the current one has `aria-current="true"`, and its row shows "3 hours ago" and "2 messages"

#### Scenario: WEB-FRONTEND-050.S2 — Keyboard and focus
- **WHEN** the user presses Enter on the project button, then ArrowDown, then Escape
- **THEN** the menu opens with focus on its first item, ArrowDown moves focus to the next item, Escape closes the menu, and focus is back on the project button

#### Scenario: WEB-FRONTEND-050.S3 — List failure falls back to the current project
- **WHEN** `GET /api/projects` fails while the user opens the menu
- **THEN** the menu shows "New project" and the current project only, and the app keeps working

#### Scenario: WEB-FRONTEND-050.S4 — Targets are at least 44 px
- **WHEN** the stylesheet of the menu is inspected
- **THEN** the menu item rule sets a `min-height` of at least 44px

### Requirement: WEB-FRONTEND-051 — Opening and creating projects
Choosing a project in the menu SHALL open it: load the project, its current revision, its messages and its runs, fetch each run's events, store its id in `localStorage`, and show its conversation and parts. "New project" SHALL create a project with `POST /api/projects`, store its id and show it with an empty chat (including the welcome block) and an empty viewport. Choosing the current project SHALL only close the menu. Switching MUST NOT cancel a run on the server, but the previous project's stream, run cards, run status and revisions MUST NOT affect the project now shown: a response that arrives after the switch is ignored, and the composer reflects only the project now shown.

#### Scenario: WEB-FRONTEND-051.S1 — Choosing a project opens its conversation
- **WHEN** the user chooses a project that has two messages, two runs and a current revision with three parts
- **THEN** the chat shows the messages in order each followed by its run card, the viewport receives the three parts, and the project's id is stored

#### Scenario: WEB-FRONTEND-051.S2 — New project starts empty
- **WHEN** the user chooses "New project" while a project with history is shown
- **THEN** `POST /api/projects` is called, the returned id is stored, the chat shows no message or run card but the "Getting started" region, and the viewport receives no parts

#### Scenario: WEB-FRONTEND-051.S3 — Choosing the current project only closes the menu
- **WHEN** the user chooses the project that is already shown
- **THEN** the menu closes and no project is loaded or created

#### Scenario: WEB-FRONTEND-051.S4 — A late response from the previous project is ignored
- **WHEN** a revision request of the previous project's run is still pending, the user switches to another project, and the request then resolves with a revision of 5 parts
- **THEN** the viewport still shows the new project's parts and the composer is ready to send

### Requirement: WEB-FRONTEND-100 — The run view-model keeps phases, decisions and revision links
The run reducer SHALL store, per step, `phase`, `decisionId` and `revisionId` (null when the event lacks them), and a map of recorded decisions (`decision.recorded`: id, text) on the run view. Folding the same stored events twice MUST give identical views (replay needs no agent), and events without the new fields (old runs) MUST fold without error.

#### Scenario: WEB-FRONTEND-100.S1 — Decision and revision links are folded
- **WHEN** `decision.recorded`, `step.started` (phase `design`, that `decision_id`) and `step.finished` (with `revision_id`) arrive
- **THEN** the view holds the decision text by id and the step carries `phase: design`, the `decisionId` and the `revisionId`

#### Scenario: WEB-FRONTEND-100.S2 — Old runs fold unchanged
- **WHEN** the stored events of a run without `decision_id`, `revision_id` and decisions are folded
- **THEN** every step has `decisionId` and `revisionId` null, the decision map is empty and nothing throws

#### Scenario: WEB-FRONTEND-100.S3 — Replay is deterministic
- **WHEN** the stored events of a run with phases and decisions are folded twice
- **THEN** both views are deeply equal and the steps group into the same phases in the same order

### Requirement: WEB-FRONTEND-101 — The run card groups steps by their recorded phase
The run card SHALL group consecutive steps by `step.phase` and label each group with the phase name from the i18n catalogue (Understand, Plan, Design, Verify, Diagnose, Redesign, Verify again). A step without a phase (old runs) MUST fall back to `verify` for a `check` step and `design` for anything else.

#### Scenario: WEB-FRONTEND-101.S1 — Phase groups in order
- **WHEN** a run's steps have phases `understand`, `design`, `design`, `verify`, `diagnose`, `redesign`, `verify_again`
- **THEN** the card shows six groups headed Understand, Design, Verify, Diagnose, Redesign and Verify again, in that order

#### Scenario: WEB-FRONTEND-101.S2 — Phase-less steps fall back
- **WHEN** a run's steps all have `phase: null`, one of them a check
- **THEN** the card shows a Design group and a Verify group, as before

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
The selected-part card SHALL show name, id, material and dimensions (WEB-FRONTEND-010), the "Ask about this" button (WEB-FRONTEND-020), an Isolate toggle (`aria-pressed`) that hides every other part until toggled off or the selection ends, and and a Lock / Unlock button (WEB-FRONTEND-071) only when the app supplies a lock handler (the handler receives the part id and the wanted state; the label follows the part's `locked` flag). Buttons are at least 44 px high.

#### Scenario: WEB-FRONTEND-123.S1 — Isolate hides the others
- **WHEN** the user activates Isolate on the selected part `P-002`, and activates it again
- **THEN** the scene draws only `P-002` first, and all parts again afterwards

#### Scenario: WEB-FRONTEND-123.S2 — Lock is a supplied slot
- **WHEN** the card renders without a lock handler, and then with one for a locked part
- **THEN** no Lock button is shown first; then "Unlock" is shown for the locked part and activating it calls the handler with the part id and `false`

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

### Requirement: WEB-FRONTEND-130 — Chat header shows the autonomy mode and an optional Related strip
The chat header SHALL show the title and the autonomy mode label ("Agentic") as read-only text (no interactive element for the mode until settings exist). A "Related" strip with requirement and reference counts, each opening its panel, SHALL render only when the app supplies it; without it nothing is rendered (no placeholder).

#### Scenario: WEB-FRONTEND-130.S1 — Mode label is read-only
- **WHEN** the chat renders
- **THEN** the header shows "Agentic" and it is not a button, link or input

#### Scenario: WEB-FRONTEND-130.S2 — Related strip only when supplied
- **WHEN** the chat renders without a related prop, and then with counts 3 and 1 and handlers
- **THEN** no Related strip exists first; then it shows "3 requirements" and "1 reference" as buttons that call their handlers

### Requirement: WEB-FRONTEND-131 — Stop is visible and announced
While a run is active the composer SHALL show a Stop button. (This adds to the Stop behaviour of WEB-FRONTEND-003.) After it is activated the composer SHALL announce "Stopping…" in a `role="status"` live region until the run ends.

#### Scenario: WEB-FRONTEND-131.S1 — Stop announces
- **WHEN** a run is active and the user activates Stop
- **THEN** the stop handler is called once and a `role="status"` element reads "Stopping…"

### Requirement: WEB-FRONTEND-132 — Run card footer: icon legend and View trace
The run card body SHALL end with a footer showing the legend of the line-type icons (skill, tool, code, check, plan, ask, each icon with its text label) and a "View trace" link that renders only when the app supplies a handler.

#### Scenario: WEB-FRONTEND-132.S1 — Legend and optional trace link
- **WHEN** an open run card renders without, and then with, a view-trace handler
- **THEN** the footer lists the six line types with labels in both cases, and the "View trace" button exists only in the second and calls the handler with the run id

### Requirement: WEB-FRONTEND-133 — Completed phases collapse to one line
A phase whose steps all succeeded SHALL be collapsed to a single line showing its status icon and label, the icons of the line types it used and a one-sentence summary (the first sentence of the phase's first recorded decision, otherwise the result summary of its last step). A phase with a failed step, and the current phase of a running run, SHALL stay expanded. The user's manual toggle overrides these defaults.

#### Scenario: WEB-FRONTEND-133.S1 — Completed phase is one line
- **WHEN** a finished run has a successful Design phase with a recorded decision "I'll add a base. Then legs."
- **THEN** the phase is collapsed, its header shows the status, the tool icon and "I'll add a base.", and its step lines (WEB-FRONTEND-006) are hidden until the user expands the phase

#### Scenario: WEB-FRONTEND-133.S2 — Failures and the current phase stay open
- **WHEN** a phase contains a failed step, and separately the last phase of a still-running run has only successful steps
- **THEN** both phases are expanded, and a manual toggle collapses them

### Requirement: WEB-FRONTEND-134 — Run outcome is honest about verification
Under the agent's closing message a run SHALL show an outcome line. "Verified" SHALL appear only when the run's latest verification report (a finished `verify_design` step) has verdict PASS and is not stale; a REPAIR or INCONCLUSIVE report shows "Not fully verified"; a run with no report shows no verification label. When the run created a revision and no check whose id contains "strength" was evaluated (status other than NOT_EVALUATED), the outcome SHALL state "Strength analysis was not run."

#### Scenario: WEB-FRONTEND-134.S1 — Verified only when the gate said so
- **WHEN** runs end with a PASS report, a REPAIR report, and no report
- **THEN** only the first shows "Verified", the second shows "Not fully verified", the third shows no verification label

#### Scenario: WEB-FRONTEND-134.S2 — Strength not run
- **WHEN** a run created a revision and its report has no evaluated strength check, and another run created no revision
- **THEN** the first shows "Strength analysis was not run." and the second does not

### Requirement: WEB-FRONTEND-140 — The drawer explains why a step ran
The step drawer SHALL show a "Why" section with the text of the decision recorded for the step (`decision_id`), and MUST NOT render the section (heading included) when the step has no decision or the decision is unknown.

#### Scenario: WEB-FRONTEND-140.S1 — Why from the recorded decision
- **WHEN** the drawer opens for a step whose `decision_id` resolves to the decision "Legs first so the shelf can rest on them"
- **THEN** a "Why" heading and that text are shown

#### Scenario: WEB-FRONTEND-140.S2 — No decision, no section
- **WHEN** the drawer opens for a step without a decision (an old run)
- **THEN** there is no "Why" heading and the other sections render as before

### Requirement: WEB-FRONTEND-141 — Code, diff and skill excerpt sections
For a `code` step the drawer SHALL show a Code section (`input.code`, monospace) and a Diff section (`output.diff`, monospace); for a `skill` step it SHALL show a "Skill excerpt" section (`output.excerpt`). A section whose source is missing or not a string is not rendered. The Raw tab stays available for every step.

#### Scenario: WEB-FRONTEND-141.S1 — Sections by step kind
- **WHEN** the drawer opens for a `code` step with code and a diff, and for a `skill` step with an excerpt
- **THEN** the first shows Code and Diff, the second shows the excerpt, and a `tool` step shows neither

### Requirement: WEB-FRONTEND-142 — Show in 3D shortcut
The drawer SHALL offer "Show in 3D" when the step relates to parts: the `parts_changed` of the revision the step created, else `output.part_ids` / `output.part_id` / `input.part_id`. Activating it SHALL select the first of those parts that exists in the displayed revision, in the viewport; the button is not shown when none exists.

#### Scenario: WEB-FRONTEND-142.S1 — Show in 3D selects a part
- **WHEN** the drawer opens for an `add_part` step that created `P-003` and the user activates "Show in 3D"
- **THEN** the shortcut handler is called with `P-003`, and for a step with no related part the button is absent

### Requirement: WEB-FRONTEND-143 — Trace and Inspector shortcuts appear when their views exist
"Open in Trace" and "Run Inspector" SHALL be shown in the drawer only when the app supplies the corresponding handler, and each handler receives the run id and step id.

#### Scenario: WEB-FRONTEND-143.S1 — Shortcuts are conditional
- **WHEN** the drawer renders without, and then with, a trace handler
- **THEN** "Open in Trace" is absent first; then present and calls the handler with the run id and step id

### Requirement: WEB-FRONTEND-070 — The Parts panel is the accessible equivalent of the 3D scene
The viewport's "Parts list" button (WEB-FRONTEND-121) SHALL toggle a Parts panel (not a permanent panel; `aria-expanded`; `Esc` closes it and that `Esc` SHALL NOT also clear the part selection, WEB-FRONTEND-010). The panel SHALL list the current revision's parts, one row each with name, mono id, kind, material, a status line (the failing required checks that name the part in the current non-stale report, as text with a status shape; "No issues found" otherwise), a visibility toggle and a lock toggle (both buttons with `aria-pressed`, ≥ 44 px, labelled with the part name). Rows SHALL be a single tab stop with arrow-key (Up/Down, Home/End) navigation; activating a row or moving to it SHALL select that part exactly like clicking it in the scene, and a part selected in the scene SHALL be marked current in the list. Hiding a part SHALL remove it from the viewport without changing the revision; the lock toggle SHALL call the lock endpoint and, on success, adopt the returned revision through the same `adoptRevision` as a restore (WEB-FRONTEND-063); a failure SHALL show a `role="alert"` message and leave the toggle unchanged.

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
`partToMesh` SHALL expose `locked` for a part; `PartsScene` and `GlbScene` SHALL draw a locked part with a dashed outline in the `--lock` colour (`sceneTheme.lock`, value of the `--lock` token `#5C5347`) and a padlock marker, selection and hover styling still applying. The selection card SHALL show a "Locked" label with a padlock shape for a locked part and a Lock / Unlock button (wired to the same endpoint as the panel) when a handler is supplied. `tokens.css` SHALL define `--lock: #5C5347`.

#### Scenario: WEB-FRONTEND-071.S1 — Mesh spec and token carry the lock
- **WHEN** a locked and an unlocked part are mapped with `partToMesh`, and `tokens.css` and `sceneTheme` are read
- **THEN** the mesh specs have `locked` true and false, `tokens.css` defines `--lock` as `#5C5347` and `sceneTheme.lock` equals it

#### Scenario: WEB-FRONTEND-071.S3 — A locked GLB node is outlined
- **WHEN** `GlbScene` renders the fixture model with part `P-002` in `lockedIds`
- **THEN** only the node `P-002` carries an outline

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

### Requirement: WEB-FRONTEND-060 — The revision and checks are one button
`TopBar` SHALL render, when a revision exists, a single `<button>` named by the revision label and the verification state: `Rev.NN`, the verification chip of WEB-FRONTEND-034 (the verdict pill with its shape and label, WEB-FRONTEND-031) and, for a non-stale report, the text `<passed> of <required> checks` where `required` is the number of `required` checks of the report and `passed` how many of them are `PASS`. A stale report SHALL show the stale shape with "Stale" and the struck-through revision instead of the count; a missing report SHALL show "Not verified". The button SHALL carry `aria-haspopup="dialog"` and `aria-expanded`, be at least 44 px high, and it SHALL sit inside the `role="status"` element of WEB-FRONTEND-034 (a status role is not valid on a button itself).

#### Scenario: WEB-FRONTEND-060.S1 — A verified design reads "3 of 4 checks"
- **WHEN** the top bar renders revision 6 with a non-stale report of four required checks, three `PASS` and one `FAIL`
- **THEN** one button contains "Rev.06", the "Needs repair" pill (a failing required check) and "3 of 4 checks", and `aria-expanded` is `false`

#### Scenario: WEB-FRONTEND-060.S2 — Stale and unverified states have no count
- **WHEN** the top bar renders a stale report of revision 5 while revision 6 is current, and a revision whose report is `null`
- **THEN** the first button shows "Stale" with "Rev.05" struck through and no "checks" count, the second shows "Not verified" and no count

### Requirement: WEB-FRONTEND-061 — The popover lists checks and revisions
Activating the button SHALL open a popover (`role="dialog"`, labelled, no scrim, the viewport stays live) holding: the checks of the current report, one row per check with the status as shape plus label (six distinct shapes), the check id, its message and part ids, and a "required" marker; and the revisions newest first (`GET /revisions`), each row with `Rev.NN`, its summary, the number of parts, and the buttons **Compare** and **Restore** (the current revision has neither). The link "Open full history" SHALL be rendered only when an `onOpenHistory` handler is supplied. While the lists load the popover SHALL show a loading line, and a failed load SHALL show an error line with a retry.

#### Scenario: WEB-FRONTEND-061.S1 — All six statuses are visible with distinct shapes
- **WHEN** the popover opens for a fixture report with one check per status (`PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE`, `STALE`)
- **THEN** six rows show six different status labels, each with its own `svg` shape, and the required checks are marked "required"

#### Scenario: WEB-FRONTEND-061.S2 — Revisions, actions and the history link
- **WHEN** the popover opens for a project with revisions 1 to 3 (current 3) without an `onOpenHistory` handler, and again with one
- **THEN** the list shows Rev.03, Rev.02, Rev.01 in that order, Rev.01 and Rev.02 each have "Compare" and "Restore", Rev.03 has neither, and "Open full history" appears only in the second case and calls the handler

#### Scenario: WEB-FRONTEND-061.S3 — Loading and failure of the revision list
- **WHEN** the revision request is pending and later a second popover open fails with a network error
- **THEN** the popover first shows a loading line, and after the failure an error line with a "Retry" button that requests the list again

### Requirement: WEB-FRONTEND-062 — The popover is keyboard and screen-reader operable
Opening the popover SHALL move focus to its first focusable element; Tab and Shift+Tab SHALL cycle within it; `Esc` SHALL close it and return focus to the button, and that `Esc` SHALL NOT also clear the part selection (WEB-FRONTEND-010) or close the step drawer; a pointer press outside SHALL close it without stealing focus; the button toggles it. The popover SHALL be named through `aria-labelledby`, every action button SHALL be at least 44 px high and have a visible focus style, and no action SHALL rely on colour alone.

#### Scenario: WEB-FRONTEND-062.S1 — Focus enters, is trapped, and returns on Escape
- **WHEN** the button is activated by keyboard, Tab is pressed past the last focusable element, and then `Esc` is pressed
- **THEN** focus first lands inside the dialog, Tab wraps to the first element, the dialog closes on `Esc` and the button has focus again with `aria-expanded` back to `false`

#### Scenario: WEB-FRONTEND-062.S2 — Outside press closes
- **WHEN** the popover is open and the user presses outside it
- **THEN** it closes and `aria-expanded` is `false`

### Requirement: WEB-FRONTEND-063 — Restore adopts the new revision
**Restore** SHALL call `POST /revisions/{n}/restore`; on success the returned revision SHALL become the current revision of the project (viewport, top bar and chat context follow it through `adoptRevision` in `useProject`), the verification SHALL be refetched because the revision number changed, the popover SHALL close and the new revision SHALL be announced politely ("Restored from Rev.NN as Rev.MM"). On failure the popover SHALL stay open with the message in a `role="alert"` element and the current revision SHALL be unchanged. While the request is pending the Restore buttons SHALL be disabled.

#### Scenario: WEB-FRONTEND-063.S1 — A successful restore changes the current revision
- **WHEN** Restore is activated on Rev.01 while Rev.03 is current and the backend answers revision 4
- **THEN** `restoreRevision(projectId, 1)` was called once, the top-bar button now reads "Rev.04", the popover is closed and the announcement mentions Rev.01 and Rev.04

#### Scenario: WEB-FRONTEND-063.S2 — A failed restore keeps everything as it was
- **WHEN** the restore request fails with status 409
- **THEN** the popover stays open, a `role="alert"` element shows the backend message, and the button still reads "Rev.03"

### Requirement: WEB-FRONTEND-064 — Compare summarises a revision against the current one
**Compare** on a revision SHALL expand, below its row, a summary read from `GET /revisions/{n}/diff/{current}` and `GET /revisions/{n}/verification`: the counts of added, removed and modified parts (as text, never colour alone), the part ids of each non-empty group, and the verdict of that revision's report as a verdict pill ("Not verified" when it has none). Activating Compare again collapses it (`aria-expanded`). A failed request SHALL show an inline error and keep the row usable.

#### Scenario: WEB-FRONTEND-064.S1 — Compare shows counts and the other revision's verdict
- **WHEN** Compare is activated on Rev.01 while Rev.03 is current, the diff answers one added, one removed and two modified parts and Rev.01's report has verdict `REPAIR`
- **THEN** the row expands with "1 added", "1 removed", "2 modified", the part ids and the "Needs repair" pill, and `aria-expanded` is `true`

#### Scenario: WEB-FRONTEND-064.S2 — Compare failure is local
- **WHEN** the diff request fails
- **THEN** an inline error appears in that row, the other rows and the Restore button still work

### Requirement: WEB-FRONTEND-065 — API client for revision history
`api/client.ts` SHALL provide `listRevisions(projectId)`, `restoreRevision(projectId, n)` (POST), `getRevisionDiff(projectId, a, b)` and `getRevisionVerification(projectId, n)` calling the endpoints of BACKEND-API-040, 041 and VERIFY-012, with the types `RevisionDiff` and `RevisionVerification` in `api/types.ts`.

#### Scenario: WEB-FRONTEND-065.S1 — Calls hit the documented paths
- **WHEN** the four functions are called with a stubbed `fetch`
- **THEN** the requests are `GET /api/projects/p/revisions`, `POST /api/projects/p/revisions/2/restore`, `GET /api/projects/p/revisions/1/diff/3` and `GET /api/projects/p/revisions/2/verification`, and the parsed bodies are returned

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
