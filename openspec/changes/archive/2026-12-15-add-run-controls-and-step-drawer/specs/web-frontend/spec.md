## MODIFIED Requirements

### Requirement: WEB-FRONTEND-033 — The step drawer lists the checks of a verification report
For a step satisfying `isVerificationStep`, the drawer's Details tab SHALL show, after the existing status and duration, the report's revision ("Rev.NN"), the verdict pill, the summary and an ordered list with one item per check: the check id in monospace, its status as shape plus label, the text "required" when `required` is true, its message and, when not empty, its part ids. The existing Input and Output JSON and the Raw tab SHALL remain. For any other step the drawer SHALL show no check list or verdict pill (the sections of WEB-FRONTEND-140..143 apply under their own conditions).

#### Scenario: WEB-FRONTEND-033.S1 — Checks are listed in report order
- **WHEN** the drawer opens for a verification step whose report has four checks (`schema_validity` PASS, `geometry_validity` PASS, `part_interference` FAIL with parts `P-004` and `P-002`, `external_dimensions` NOT_EVALUATED with `required` false)
- **THEN** the dialog lists the four checks in that order, each with its id and a status shape and label, marks the first three "required", shows the failing check's message and `P-004`, `P-002`, and shows "Rev.NN" of the report with the "Needs repair" pill

#### Scenario: WEB-FRONTEND-033.S2 — Other steps keep the old drawer
- **WHEN** the drawer opens for a finished `add_part` step
- **THEN** no check list or verdict pill is rendered and the Input and Output JSON are shown as before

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

## ADDED Requirements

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
