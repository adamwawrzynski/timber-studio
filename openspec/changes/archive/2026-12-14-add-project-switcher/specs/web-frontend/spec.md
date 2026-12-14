## MODIFIED Requirements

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

## ADDED Requirements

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
