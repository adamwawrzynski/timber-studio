## ADDED Requirements

### Requirement: WEB-FRONTEND-170 — Trace is built only from one run's events
The Trace view SHALL take the events of one run and derive a lane model from them with a pure function (`buildTrace(events)`); it SHALL NOT draw a static diagram or read any other source. The same events SHALL produce the same model whether they arrived live or were loaded after reload.

#### Scenario: WEB-FRONTEND-170.S1 — Live and reloaded events give the same model
- **WHEN** the events of a run are folded incrementally and, separately, loaded at once
- **THEN** `buildTrace` returns deeply equal models

### Requirement: WEB-FRONTEND-171 — Six swimlanes
The model SHALL have the lanes You (the user message that started the run), Agent decisions (`decision.recorded`), Tools (steps of kind tool, code, plan, ask), Skills (kind skill), Verification gate (kind check) and Project revisions (`revision.created`), each item ordered by `seq` and carrying status (as shape plus text), name and duration where known. A lane with no items SHALL still be shown, labelled "None in this run".

#### Scenario: WEB-FRONTEND-171.S1 — Events land in their lanes
- **WHEN** a run has one decision, a tool step, a check step and a revision
- **THEN** the Agent decisions, Tools, Verification gate and Project revisions lanes hold one item each and the Skills lane is empty

### Requirement: WEB-FRONTEND-172 — Selecting an event opens the drawer; revisions link to History
Activating a step item SHALL open the step drawer (WEB-FRONTEND-140) for that step. A revision item SHALL offer "Open in History" only when the app supplies the handler, which receives the revision number.

#### Scenario: WEB-FRONTEND-172.S1 — Step item opens the drawer
- **WHEN** a tool item is activated
- **THEN** the open-step handler is called with the run and that step

#### Scenario: WEB-FRONTEND-172.S2 — History link is conditional
- **WHEN** the view renders without, and then with, a history handler
- **THEN** "Open in History" is absent first; then present and calls the handler with the revision number

### Requirement: WEB-FRONTEND-173 — Trace has a text equivalent
The view SHALL include a chronological list (`<ol>`) of all items with lane name, label and status as text, available to screen readers, and the lanes SHALL not rely on colour alone.

#### Scenario: WEB-FRONTEND-173.S1 — The list matches the model
- **WHEN** the view renders a run with five items
- **THEN** the ordered list has five entries in `seq` order each naming its lane and status

### Requirement: WEB-FRONTEND-174 — Trace and Inspector open in place of the chat and from every entry point
The Trace and the Inspector SHALL replace the chat like the other panels (the chat stays mounted so runs keep streaming; only one replacing panel is open at a time, opening one closes another) with "← Back to chat", which closes the panel and returns focus to the control that opened it. The run card's "View trace" link (WEB-FRONTEND-132) and the drawer's "Open in Trace" and "Run Inspector" shortcuts (WEB-FRONTEND-143) SHALL open them for that run; the app SHALL expose `openTrace(runId)` and `openInspector(runId)` for the `⋯` menu, defaulting to the latest run.

#### Scenario: WEB-FRONTEND-174.S1 — Run-card link opens the Trace of that run
- **WHEN** "View trace" is activated on the card of run 2
- **THEN** the Trace panel is shown for run 2 and "← Back to chat" returns to the chat

### Requirement: WEB-FRONTEND-180 — Inspector event tree and detail
The Inspector SHALL list the run's events as a tree (steps with their decision, revision and finish events as children), with a detail pane showing the selected event's input and output in monospace, JSON deeper or longer than a threshold collapsed behind a "Show more" control, and a "Copy ID" button that copies the event or step id.

#### Scenario: WEB-FRONTEND-180.S1 — Selecting shows detail
- **WHEN** a step node is selected
- **THEN** the detail pane shows its input and output as mono text

#### Scenario: WEB-FRONTEND-180.S2 — Large JSON collapses and ids copy
- **WHEN** a step's output has more than 40 lines when formatted and "Copy ID" is activated
- **THEN** only a prefix is shown until "Show more" is activated, and the clipboard receives the step id

### Requirement: WEB-FRONTEND-181 — Inspector filters
A filter with All, Model, Tools and Errors SHALL narrow the tree: Model = assistant and decision events, Tools = steps, Errors = failed steps and a failed run. The active filter is `aria-pressed` and the count of shown events is announced politely.

#### Scenario: WEB-FRONTEND-181.S1 — Errors filter
- **WHEN** the run has 6 events of which one step failed and "Errors" is chosen
- **THEN** only the failed step is listed and "1 event" is announced

### Requirement: WEB-FRONTEND-182 — Cost, tokens and latency
The Inspector SHALL show the totals from `run.finished.usage` (input tokens, output tokens, iterations, tool calls) and each step's duration; a run without `run.finished` SHALL show "Run still in progress" instead of totals.

#### Scenario: WEB-FRONTEND-182.S1 — Totals and per-step latency
- **WHEN** a finished run has usage 1200 input, 340 output tokens and a step with `duration_ms` 250
- **THEN** the totals and "250 ms" are shown

### Requirement: WEB-FRONTEND-183 — Secrets never reach the DOM
Every value rendered by the Trace or the Inspector views (the step drawer, WEB-FRONTEND-007, is a separate component and is unchanged by this requirement) SHALL pass through `redact`, which replaces (a) the value of any key whose name matches `key|token|secret|password|authorization` (case-insensitive) and (b) any string that looks like a credential (`sk-…`, `Bearer …`, 32+ character base64/hex runs) with "redacted" shown with a padlock icon and `aria-label`. Redaction SHALL apply to the text, the Copy ID source, and the collapsed remainder.

#### Scenario: WEB-FRONTEND-183.S1 — A key-like string is not rendered
- **WHEN** an event input contains `{"api_key": "sk-abc123secret", "note": "uses Bearer abcdef0123456789abcdef0123456789"}`
- **THEN** neither `sk-abc123secret` nor the bearer token appears anywhere in the rendered Trace or Inspector, and "redacted" does

#### Scenario: WEB-FRONTEND-183.S2 — Ordinary text is untouched
- **WHEN** an input contains `{"part_id": "P-003", "width_mm": 800}`
- **THEN** it is rendered unchanged
