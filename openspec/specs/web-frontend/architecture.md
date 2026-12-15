# web-frontend — Code Paths

Diagram of `web/src/` (App.tsx, components/, revisions/, parts/, ask/, viewport/, verification/, state/, api/, i18n/), annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class. Regenerated on each run; put manual notes in the spec's requirement text.

Not diagrammed (no branch beyond rendering props or a constant lookup): `UserMessage`, `StatusBadge` / `StatusIcon` (icon + label lookup by status), `sceneTheme`, `main.tsx`, CSS and token files, and the one-line wrappers of `api/client.ts` (`getConfig`, `listProjects`, `createProject`, `getProject`, `getMessages`, `listRuns`, `getRevision`, `startRun`, `getRun`, `cancelRun` go through `request`; `getVerification` is WEB-FRONTEND-034; `listRevisions`, `restoreRevision`, `getRevisionDiff`, `getRevisionVerification` are WEB-FRONTEND-065 and hit exactly the paths of 065.S1; `lockPart` is WEB-FRONTEND-070; `answerQuestion` is WEB-FRONTEND-080). WEB-FRONTEND-019 (coverage scanner) lives in `scripts/check_requirement_coverage.py`, outside `web/src`. Calls into other separately diagrammed functions are drawn as plain text edges.

Not diagrammed (purely presentational, no branches beyond rendering props): `UserMessage`, `ReconnectingBanner` (a single `attempt`/`MAX_ATTEMPTS` label, `MAX_ATTEMPTS` imported from `state/useRunStream.ts`), `TopBar` tab rendering (its verification chip is diagrammed below), `ViewportControls` (one `OrbitControls` with `mouseButtonsFor(tool)`), `Toolbar`, `ViewControls`, `ExplodeSlider`, `ShortcutsHelp` (props in, buttons out), `CameraRig` (imperative camera moves built from `cameraMath`), `sceneTheme`, `partBounds`, CSS/token files. WEB-FRONTEND-019 (coverage scanner) lives in `scripts/check_requirement_coverage.py`, outside `web/src`.

## `parseFrame` (api/sse.ts)

```mermaid
flowchart TD
    A(["parseFrame(frame text)"]) --> B["for each line: skip ':' comments; keep only data: fields"]
    B --> C{"any data line?"}
    C -->|no| D(["null: comment or keep-alive frame"])
    C -->|yes| E["JSON.parse of the joined data lines"]
    E --> F{"valid JSON?"}
    F -->|no| G(["null: malformed frame dropped"])
    F -->|yes| H(["AgentEvent"])
    r4[["WEB-FRONTEND-004"]]
    H -.->|"WEB-FRONTEND-004<br/>S1 SSE frames are parsed"| r4
    D -.->|"WEB-FRONTEND-004<br/>S1 nothing for comments"| r4
```

## `subscribeRun` (api/sse.ts)

```mermaid
flowchart TD
    A(["subscribeRun(runId, after, signal)"]) --> B["fetch /api/runs/id/events?after=N, Accept text/event-stream"]
    B --> C{"res.ok and body?"}
    C -->|no| D(["throw Error HTTP status"])
    C -->|yes| E["read chunk, decode, normalise CRLF to LF"]
    E --> F{"done?"}
    F -->|yes| G(["return: caller decides to resume"])
    F -->|no| H{"complete frame ending in blank line?"}
    H -->|no| E
    H -->|yes| I["parseFrame(frame)"]
    I --> J{"event is null?"}
    J -->|yes| H
    J -->|no| K["yield event"]
    K --> L{"event.type is run.finished?"}
    L -->|yes| M(["return; finally reader.cancel"])
    L -->|no| H
    r4[["WEB-FRONTEND-004"]]
    B -.->|"WEB-FRONTEND-004<br/>S2 resume with after=seq"| r4
    K -.->|"WEB-FRONTEND-004<br/>S1 one event per complete frame"| r4
    M -.->|"WEB-FRONTEND-004<br/>S3 stream closes on run.finished"| r4
```

## `detailMessage` (api/client.ts)

```mermaid
flowchart TD
    A(["detailMessage(body, fallback)"]) --> B{"body.detail is a string?"}
    B -->|yes| C(["detail"])
    B -->|no| D{"detail is an array?"}
    D -->|no| E(["fallback = statusText"])
    D -->|yes| F["collect string msg fields"]
    F --> G{"any msg?"}
    G -->|yes| H(["msgs joined with '; '"])
    G -->|no| E
    r18[["WEB-FRONTEND-018"]]
    C -.->|"WEB-FRONTEND-018<br/>S1 Error mapping (string detail)"| r18
    H -.->|"WEB-FRONTEND-018<br/>S2 Validation detail list becomes one message"| r18
```

## `request` (api/client.ts)

```mermaid
flowchart TD
    A(["request(method, path, body)"]) --> B["fetch /api + path, JSON body when given"]
    B --> C{"fetch threw?"}
    C -->|yes| D(["throw ApiError status 0"])
    C -->|no| E["response.json or null"]
    E --> F{"response.ok?"}
    F -->|yes| G(["return parsed body"])
    F -->|no| H["detailMessage(parsed, statusText)"]
    H --> I(["throw ApiError status, message"])
    r18[["WEB-FRONTEND-018"]]
    D -.->|"WEB-FRONTEND-018<br/>S1 network failure is status 0"| r18
    I -.->|"WEB-FRONTEND-018<br/>S1 404 detail, S2 422 list"| r18
```

## state/runReducer.ts — `reduce` / `apply`

```mermaid
flowchart TD
    A(["reduce(state, event)"]) --> B{"event.seq <= state.lastSeq?"}
    B -->|yes| C(["return state unchanged (dedupe)"])
    B -->|no| G0{"event.seq > lastSeq + 1?"}
    G0 -->|yes| G1(["needsResync = true; event not applied"])
    G0 -->|no| D{"apply: event.type"}
    D -->|"run.started"| E["provider, model, startedAt"]
    D -->|"assistant.delta"| F["append to streaming text"]
    D -->|"assistant.message"| G["final text replaces the deltas"]
    D -->|"step.started"| H["add step running: phase, decisionId (or null), revisionId null"]
    D -->|"step.finished"| I["close step: status, output, error, duration, revisionId (or null)"]
    D -->|"decision.recorded"| DR["decisions[decision_id] = text"]
    D -->|"revision.created"| J["add revision"]
    D -->|"run.finished"| K["status, usage, error, finishedAt"]
    D -->|"unknown type"| L["return state unchanged: only the cursor moves, event not stored"]
    E --> M(["state with lastSeq = event.seq; event kept for Raw"])
    F --> M
    G --> M
    H --> M
    I --> M
    DR --> M
    J --> M
    K --> M
    L --> M2(["lastSeq = event.seq"])
    C -.->|"WEB-FRONTEND-005\nScenario S3: duplicates ignored"| R5[[WEB-FRONTEND-005]]
    G1 -.->|"WEB-FRONTEND-005\nScenario S3: gap sets needsResync"| R5
    L -.->|"WEB-FRONTEND-005\nScenario S3: unknown types ignored"| R5
    I -.->|"WEB-FRONTEND-005\nScenario S1: step lifecycle"| R5
    G -.->|"WEB-FRONTEND-005\nScenario S2: assistant text assembly"| R5
    K -.->|"WEB-FRONTEND-005\nScenario S4: run completion"| R5
    DR -.->|"WEB-FRONTEND-100\nScenario S1: decision and revision links folded"| R100[[WEB-FRONTEND-100]]
    H -.->|"WEB-FRONTEND-100\nScenario S2: old runs fold with null links"| R100
    M -.->|"WEB-FRONTEND-100\nScenario S3: replay is deterministic"| R100
```

## `foldEvents` and `runDurationMs` (state/runReducer.ts)

```mermaid
flowchart TD
    A(["foldEvents(runId, events)"]) --> B["initialRunState(runId), then reduce each event"]
    B --> C(["RunView"])
    D(["runDurationMs(run)"]) --> E{"startedAt and finishedAt?"}
    E -->|yes| F(["difference in ms"])
    E -->|no| G(["null"])
    r8[["WEB-FRONTEND-008"]]
    C -.->|"WEB-FRONTEND-008<br/>S2 card rendered from stored events"| r8
```

## `useRunStream` (state/useRunStream.ts)

```mermaid
flowchart TD
    A(["useRunStream(runId, initial)"]) --> B{"runId null?"}
    B -->|yes| C(["no effect"])
    B -->|no| D["current = initial or initialRunState; status open"]
    D --> E{"aborted or run finished?"}
    E -->|yes| Z(["end of loop"])
    E -->|no| F["subscribe(runId, current.lastSeq)"]
    F --> G["reduce each event"]
    G --> H{"needsResync?"}
    H -->|yes| I["current = foldEvents(getRun(runId).events); continue"]
    I --> E
    H -->|no| J["attempt = 0; markOpen"]
    J --> K{"run finished?"}
    K -->|yes| Y(["return: stream closed"])
    K -->|no| G
    F --> L{"stream ended or threw?"}
    L -->|"aborted"| Z
    L -->|"dropped"| M["attempt += 1"]
    M --> N{"attempt > MAX_ATTEMPTS 5?"}
    N -->|no| O["status reconnecting attempt n; sleep backoff 500ms doubling, cap 8s"]
    O --> E
    N -->|yes| P["status lost; wait for retryNow or stayOffline"]
    P --> Q{"woken by"}
    Q -->|"retryNow"| R["attempt = 0; markOpen"]
    R --> E
    Q -->|"stayOffline"| S(["status offline; abort"])
    r4[["WEB-FRONTEND-004"]]
    r12[["WEB-FRONTEND-012"]]
    I -.->|"WEB-FRONTEND-004<br/>S4 Sequence gap triggers resync"| r4
    F -.->|"WEB-FRONTEND-004<br/>S2 Resume after a dropped stream"| r4
    Y -.->|"WEB-FRONTEND-004<br/>S3 Stream closes on run.finished"| r4
    O -.->|"WEB-FRONTEND-012<br/>S1 Automatic reconnection"| r12
    P -.->|"WEB-FRONTEND-012<br/>S2 Manual retry after exhaustion"| r12
    S -.->|"WEB-FRONTEND-012<br/>S2 Stay offline keeps the steps"| r12
```

## `bootstrap` (state/useProject.ts)

```mermaid
flowchart TD
    A(["bootstrap(api, storage, openId)"]) --> B{"openId given?"}
    B -->|yes| C["openProject(openId)"]
    B -->|no| D{"stored id in localStorage?"}
    D -->|no| E["createFresh: POST /api/projects, GET /api/config"]
    D -->|yes| F["openProject(stored, onlyIfEmpty)"]
    F --> G{"result"}
    G -->|"project has no messages"| H(["reuse stored project"])
    G -->|"project has messages"| E
    G -->|"ApiError 404"| I["remove stored id"]
    I --> E
    G -->|"other error"| J(["rethrow: caller shows alert"])
    E --> K(["new project, empty chat"])
    C --> L(["opened project: messages, runs with events, revision"])
    r2[["WEB-FRONTEND-002"]]
    r51[["WEB-FRONTEND-051"]]
    r8[["WEB-FRONTEND-008"]]
    E -.->|"WEB-FRONTEND-002<br/>S1 First visit creates a project"| r2
    H -.->|"WEB-FRONTEND-002<br/>S2 Stored empty project is reused"| r2
    I -.->|"WEB-FRONTEND-002<br/>S3 Unknown stored project is replaced"| r2
    G -.->|"WEB-FRONTEND-002<br/>S4 Stored project with messages is not restored"| r2
    L -.->|"WEB-FRONTEND-051<br/>S1 Choosing a project opens its conversation"| r51
    L -.->|"WEB-FRONTEND-008<br/>S2 Opening a project with an active run"| r8
```

## `toTranscript` (state/useProject.ts)

```mermaid
flowchart TD
    A(["toTranscript(messages, runs)"]) --> B["for each message"]
    B --> C{"role is user?"}
    C -->|no| D["skip: stored assistant messages are not rendered"]
    C -->|yes| E["push user item"]
    E --> F{"run with message.run_id exists?"}
    F -->|yes| G["push run item right after"]
    F -->|no| B
    G --> B
    B --> H["runs never shown: append at the end"]
    H --> I(["transcript"])
    r8[["WEB-FRONTEND-008"]]
    D -.->|"WEB-FRONTEND-008<br/>S3 Stored assistant messages are not rendered twice"| r8
    G -.->|"WEB-FRONTEND-008<br/>S3 user message directly before its card"| r8
    H -.->|"WEB-FRONTEND-008<br/>S4 A run without assistant text is still shown"| r8
```

## `useProject` (state/useProject.ts)

```mermaid
flowchart TD
    subgraph SEND["send(text, contextPartId)"]
        S1(["send"]) --> S2{"project data loaded?"}
        S2 -->|no| S3(["return false"])
        S2 -->|yes| S4["body = '@id text' when a part is selected; sending = true"]
        S4 --> S5["POST /api/projects/id/runs"]
        S5 --> S6{"result"}
        S6 -->|"202 run_id"| S7["still the same project? append user message and run item, status running"]
        S7 --> S8(["return true"])
        S6 -->|"409"| S9(["alert 'run already active', return false"])
        S6 -->|"other error"| S10(["alert describe(error), return false"])
    end
    subgraph SWITCH["open(id) / startNew() via change"]
        W1(["open or startNew"]) --> W2{"open of the shown project?"}
        W2 -->|yes| W3(["resolve, nothing loaded"])
        W2 -->|no| W4["++switches; load()"]
        W4 --> W5{"still the latest switch?"}
        W5 -->|no| W6(["answer ignored"])
        W5 -->|yes| W7["apply: store id, requestedRevision, clear alert, setData"]
    end
    subgraph CANCEL["cancel()"]
        C1(["cancel"]) --> C2{"active run?"}
        C2 -->|yes| C3["POST /api/runs/id/cancel"]
        C3 --> C4{"failed?"}
        C4 -->|yes| C5(["alert describe(error)"])
        C2 -->|no| C6(["nothing"])
    end
    subgraph REPORT["reportRun(run)"]
        R1(["reportRun"]) --> R2["record run status"]
        R2 --> R3{"newest revision number > requestedRevision?"}
        R3 -->|no| R4(["nothing"])
        R3 -->|yes| R5["GET revision number"]
        R5 --> R6{"fetch ok and project still shown?"}
        R6 -->|ok| R7(["swap current revision"])
        R6 -->|"failed"| R8(["alert 'revision failed'; previous revision kept"])
    end
    subgraph ADOPT["adoptRevision(revision) and finishedRuns"]
        A1(["adoptRevision"]) --> A2["requestedRevision = max; set current revision"]
        A3(["finishedRuns"]) --> A4["count of run statuses that are not running"]
    end
    r2[["WEB-FRONTEND-002"]]
    r3[["WEB-FRONTEND-003"]]
    r9[["WEB-FRONTEND-009"]]
    r14[["WEB-FRONTEND-014"]]
    r34[["WEB-FRONTEND-034"]]
    r51[["WEB-FRONTEND-051"]]
    r63[["WEB-FRONTEND-063"]]
    S8 -.->|"WEB-FRONTEND-003<br/>S1 Submit starts and follows a run"| r3
    S9 -.->|"WEB-FRONTEND-003<br/>S4 Active-run conflict is reported"| r3
    S10 -.->|"WEB-FRONTEND-003<br/>S6 Other failures add nothing"| r3
    W7 -.->|"WEB-FRONTEND-051<br/>S1, S2 open and new project"| r51
    W3 -.->|"WEB-FRONTEND-051<br/>S3 Choosing the current project only closes the menu"| r51
    W6 -.->|"WEB-FRONTEND-051<br/>S4 A late response is ignored"| r51
    R7 -.->|"WEB-FRONTEND-009<br/>S3 Revision swap keeps the scene populated"| r9
    R8 -.->|"WEB-FRONTEND-009<br/>S3 failed request keeps revision and shows an alert"| r9
    C5 -.->|"WEB-FRONTEND-014<br/>cancel error alert: no scenario for the failure"| r14
    A2 -.->|"WEB-FRONTEND-063<br/>S1 A successful restore changes the current revision"| r63
    A4 -.->|"WEB-FRONTEND-034<br/>S4 A run ending refreshes the chip"| r34
```

## `useReducedMotion` (state/useReducedMotion.ts)

```mermaid
flowchart TD
    A(["useReducedMotion()"]) --> B{"window.matchMedia supported?"}
    B -->|no| C(["false"])
    B -->|yes| D["subscribe to prefers-reduced-motion: reduce"]
    D --> E{"matches?"}
    E -->|yes| F(["true"])
    E -->|no| C
    r15[["WEB-FRONTEND-015"]]
    F -.->|"WEB-FRONTEND-015<br/>S3 Reduced motion"| r15
```

## `useStreamFeed` (App.tsx)

```mermaid
flowchart TD
    A(["useStreamFeed(runId, initialEvents, follow)"]) --> B["initial = foldEvents(runId, initialEvents)"]
    B --> C{"follow?"}
    C -->|yes| D["useRunStream(runId, initial): live run, streamStatus, retry, stayOffline"]
    C -->|no| E["useRunStream(null): run = initial"]
    r8[["WEB-FRONTEND-008"]]
    D -.->|"WEB-FRONTEND-008<br/>S2 resumes streaming for a running run"| r8
    E -.->|"WEB-FRONTEND-008<br/>S4 finished runs are rendered from stored events"| r8
```

## `App` (App.tsx)

```mermaid
flowchart TD
    A(["App(api, storage, projectId, useRunFeed, verificationApi, actionsApi)"]) --> B["useProject(); useVerification(project id, revision number, finishedRuns)"]
    B --> C{"shown project id changed?"}
    C -->|yes| D["reset selection, draft, open step, dismissed budgets, panel, hidden ids, lock suggestion, lock error, parts panel"]
    C -->|no| E["parts = current revision parts"]
    D --> E
    E --> F["selected = pruneSelection(parts, selectedId)"]
    F --> G["TopBar: revisions actions with onRestored = adoptRevision; projects menu actions"]
    F --> H["Chat: transcript, renderRunStatus, onPickExample set only once the project is loaded"]
    H --> I{"composer onSend(text)"}
    I --> J["clear lock suggestion; p.send(text, selected)"]
    J --> K{"sent?"}
    K -->|no| L(["return false; suggestion stays empty"])
    K -->|yes| M["suggestLocks(selected chip + text, parts)"]
    M --> N{"any ids?"}
    N -->|yes| O["show LockSuggestion"]
    N -->|no| P["no suggestion"]
    H --> Q["composer: sending = p.sending or composerDisabled(config); chip '@id name' from selection; placeholder for empty transcript"]
    H --> R["NoKeyCallout, LiveAgentOffNotice, RequirementChips and RequirementsToast under the transcript"]
    G --> G2["actions slot: Requirements / References / Settings buttons open a panel that replaces the chat (M2, REQUIREMENTS / REFERENCES / SETTINGS specs)"]
    F --> S["Viewport(parts without hidden ids, alsoHidden, projectId, revisionNumber, onAsk, onToggleLock, onTogglePartsList)"]
    S --> S2["onTogglePartsList: toggles the partsOpen state read by PartsLayer"]
    S --> T{"onAsk"}
    T --> U["setDraft(Tell me about this part.): replaces text, focuses, sends nothing"]
    S --> V{"onToggleLock from the selection card"}
    V --> W["lockPart then adoptRevision"]
    W --> X{"failed?"}
    X -->|yes| Y["role=alert 'Could not change the lock' over the viewport"]
    F --> Z["PartsLayer(open = partsOpen, parts incl. hidden, hidden ids, verification, toggles)"]
    Z --> Z1["toggleHidden: viewport only, revision unchanged"]
    Z --> Z2["toggleLock: lockPart then adoptRevision; rejects to the panel"]
    O --> LS["LockSuggestion onLock: toggleLock(id, true) per id, then clear"]
    F --> AA{"StepDrawer open?"}
    AA -->|yes| AB["StepDrawer(step, run events, trigger, decisions, revisions, part ids, onShowIn3D)"]
    F --> AC{"p.alert equals the revision error text?"}
    AC -->|yes| AD["Viewport revisionError alert"]
    r1[["WEB-FRONTEND-001"]]
    r3[["WEB-FRONTEND-003"]]
    r7[["WEB-FRONTEND-007"]]
    r10[["WEB-FRONTEND-010"]]
    r20[["WEB-FRONTEND-020"]]
    r41[["WEB-FRONTEND-041"]]
    r42[["WEB-FRONTEND-042"]]
    r63[["WEB-FRONTEND-063"]]
    r70[["WEB-FRONTEND-070"]]
    r71[["WEB-FRONTEND-071"]]
    r72[["WEB-FRONTEND-072"]]
    r11[["WEB-FRONTEND-011"]]
    r9[["WEB-FRONTEND-009"]]
    r51[["WEB-FRONTEND-051"]]
    r34[["WEB-FRONTEND-034"]]
    G -.->|"WEB-FRONTEND-001<br/>S1 Two-pane workspace"| r1
    G -.->|"WEB-FRONTEND-063<br/>S1 restored revision becomes current"| r63
    G -.->|"WEB-FRONTEND-034<br/>S1, S2 chip follows the revision"| r34
    D -.->|"WEB-FRONTEND-051<br/>S4 previous project does not affect the new one"| r51
    F -.->|"WEB-FRONTEND-010<br/>S3 Selection pruned on new revision"| r10
    Q -.->|"WEB-FRONTEND-010<br/>S2 Selection becomes message context"| r10
    Q -.->|"WEB-FRONTEND-042<br/>S1 Placeholder follows the chat state"| r42
    R -.->|"WEB-FRONTEND-011<br/>S1 Missing key"| r11
    H -.->|"WEB-FRONTEND-041<br/>S1 Example fills the composer without sending"| r41
    U -.->|"WEB-FRONTEND-020<br/>S1 Ask about this prefills the composer"| r20
    J -.->|"WEB-FRONTEND-003<br/>S1 Submit starts and follows a run"| r3
    M -.->|"WEB-FRONTEND-072<br/>S1 Detection of keep phrase and mentioned parts"| r72
    LS -.->|"WEB-FRONTEND-072<br/>S2 Lock and No"| r72
    Z1 -.->|"WEB-FRONTEND-070<br/>S4 Visibility toggle hides without changing the revision"| r70
    Z2 -.->|"WEB-FRONTEND-070<br/>S5 Lock toggle uses the endpoint"| r70
    W -.->|"WEB-FRONTEND-071<br/>S2 selection card offers Lock and Unlock"| r71
    AB -.->|"WEB-FRONTEND-007<br/>S1 Drawer shows step details"| r7
    AD -.->|"WEB-FRONTEND-009<br/>S3 failed request keeps revision and shows an alert"| r9
```

## `renderRunStatus` (closure in App.tsx)

```mermaid
flowchart TD
    A(["renderRunStatus(feed)"]) --> B["ReconnectingBanner(streamStatus)"]
    A --> C["ConnectionLostCallout(streamStatus, retry, stayOffline)"]
    A --> M2a["latest run only (M2): BudgetMeter when config has limits; ApprovalCallout when autonomy is ask and the run needs approval"]
    A --> D["AskCard(run, actionsApi)"]
    A --> E{"run.status budget_exceeded and not dismissed?"}
    E -->|no| F(["no budget callout"])
    E -->|yes| G["BudgetCallout(iterations, latest revision number)"]
    G --> H{"user action"}
    H -->|"Stop here"| I(["dismiss this run's callout"])
    H -->|"Continue"| J["dismiss; raise the limits (M2 raiseLimitThenContinue), then send 'continue' prompt restating the run's original request, with selected part context"]
    r12[["WEB-FRONTEND-012"]]
    r13[["WEB-FRONTEND-013"]]
    r80[["WEB-FRONTEND-080"]]
    B -.->|"WEB-FRONTEND-012<br/>S1 Automatic reconnection"| r12
    C -.->|"WEB-FRONTEND-012<br/>S2 Manual retry after exhaustion"| r12
    D -.->|"WEB-FRONTEND-080<br/>S1, S3 question card"| r80
    G -.->|"WEB-FRONTEND-013<br/>S1 Budget callout"| r13
    I -.->|"WEB-FRONTEND-013<br/>S1 Stop here removes the callout"| r13
```

## `TopBar` (components/TopBar.tsx)

```mermaid
flowchart TD
    A(["TopBar(projectName, revisionNumber, verification, projects, revisions)"]) --> B["logo; tablist Design selected, Assembly and Analysis aria-disabled"]
    A --> C{"projectName and projects?"}
    C -->|yes| D["ProjectMenu"]
    C -->|"projectName only"| E["plain project name span"]
    C -->|"no name"| F["nothing"]
    A --> G{"revisionNumber is null?"}
    G -->|yes| H(["no revision button, no request"])
    G -->|no| I["span role=status wrapping RevisionButton(expanded = open)"]
    I --> J{"button clicked"}
    J --> K["toggle open"]
    K --> L{"open and revisions actions given?"}
    L -->|no| M(["nothing rendered"])
    L -->|yes| N["RevisionPopover"]
    N --> O{"popover result"}
    O -->|"onClose(refocus)"| P["close; refocus the button when asked"]
    O -->|"onRestored(revision, from)"| Q["revisions.onRestored(revision); polite text 'Restored from Rev.NN as Rev.MM'; close with refocus"]
    r1[["WEB-FRONTEND-001"]]
    r34[["WEB-FRONTEND-034"]]
    r50[["WEB-FRONTEND-050"]]
    r60[["WEB-FRONTEND-060"]]
    r62[["WEB-FRONTEND-062"]]
    r63[["WEB-FRONTEND-063"]]
    B -.->|"WEB-FRONTEND-001<br/>S2 Unavailable tabs"| r1
    D -.->|"WEB-FRONTEND-050<br/>S1 Menu lists new project, then the projects"| r50
    H -.->|"WEB-FRONTEND-034<br/>S3 No report and no revision"| r34
    I -.->|"WEB-FRONTEND-060<br/>one button inside the role=status element"| r60
    I -.->|"WEB-FRONTEND-034<br/>S1 current report shows its verdict"| r34
    P -.->|"WEB-FRONTEND-062<br/>S1 focus returns to the button on Escape"| r62
    Q -.->|"WEB-FRONTEND-063<br/>S1 announcement mentions Rev.01 and Rev.04"| r63
```

## `checkCounts` and `RevisionButton` (revisions/RevisionButton.tsx)

```mermaid
flowchart TD
    A(["RevisionButton(revisionNumber, verification, expanded, onClick)"]) --> B["button.revbtn aria-haspopup=dialog, aria-expanded; label Rev.NN"]
    B --> C{"verification answer present?"}
    C -->|no| D["Rev.NN only: no pill while loading"]
    C -->|yes| E{"report is null?"}
    E -->|yes| F["VerdictPill none: Not verified"]
    E -->|no| G{"verification.stale?"}
    G -->|yes| H["VerdictPill stale with the report's revision; no count"]
    G -->|no| I["VerdictPill report.verdict"]
    I --> J["checkCounts(report): required checks, how many PASS"]
    J --> K(["'passed of total checks'"])
    r34[["WEB-FRONTEND-034"]]
    r60[["WEB-FRONTEND-060"]]
    K -.->|"WEB-FRONTEND-060<br/>S1 A verified design reads 3 of 4 checks"| r60
    H -.->|"WEB-FRONTEND-060<br/>S2 Stale and unverified states have no count"| r60
    F -.->|"WEB-FRONTEND-060<br/>S2 Not verified, no count"| r60
    I -.->|"WEB-FRONTEND-034<br/>S1 A current report shows its verdict"| r34
    H -.->|"WEB-FRONTEND-034<br/>S2 A newer revision turns the chip stale"| r34
    F -.->|"WEB-FRONTEND-034<br/>S3 Not verified"| r34
```

## `DiffSummary` (revisions/RevisionPopover.tsx)

```mermaid
flowchart TD
    A(["DiffSummary(diff, verification)"]) --> B["groups: added, removed, modified part ids"]
    B --> C["list: 'n added', 'n removed', 'n modified' as text; ids of each non-empty group"]
    C --> D{"all groups empty?"}
    D -->|yes| E["muted text: same as current"]
    D -->|no| F["no extra line"]
    C --> G{"verification.report is null?"}
    G -->|yes| H["VerdictPill none"]
    G -->|no| I["VerdictPill report.verdict"]
    r64[["WEB-FRONTEND-064"]]
    C -.->|"WEB-FRONTEND-064<br/>S1 counts and part ids"| r64
    I -.->|"WEB-FRONTEND-064<br/>S1 the other revision's verdict"| r64
    H -.->|"WEB-FRONTEND-064<br/>Not verified when it has none"| r64
```

## `RevisionPopover` (revisions/RevisionPopover.tsx)

```mermaid
flowchart TD
    subgraph OPEN["mount"]
        O1(["popover mounted"]) --> O2["focus the dialog root"]
        O1 --> O3["listRevisions(projectId)"]
        O3 --> O4{"result"}
        O4 -->|ok| O5["list newest first: Rev.NN, summary, parts count"]
        O4 -->|error| O6["error line with Retry"]
        O6 -->|"Retry"| O3
        O3 --> O7["loading line while pending"]
        O5 --> O8{"row is the current revision?"}
        O8 -->|yes| O9["'current' text, no Compare or Restore"]
        O8 -->|no| O10["Compare and Restore buttons"]
        O1 --> O11["checks section: report null gives 'no report'; else one row per check with shape+label, id, required, message, part ids"]
        O1 --> O12{"onOpenHistory given?"}
        O12 -->|yes| O13["Open full history link"]
        O12 -->|no| O14["no link"]
    end
    subgraph KEYS["keyboard and pointer"]
        K1{"event"} -->|"Escape (document, capture)"| K2["stopPropagation; onClose(refocus)"]
        K1 -->|"Tab / Shift+Tab inside"| K3["wrap between first and last focusable"]
        K1 -->|"pointerdown outside, not on .revbtn"| K4["onClose without refocus"]
    end
    subgraph RESTORE["restore(number)"]
        R1(["Restore"]) --> R2["restoring = true; clear alert; restoreRevision(projectId, number)"]
        R2 --> R3{"result"}
        R3 -->|ok| R4(["onRestored(revision, number)"])
        R3 -->|error| R5["role=alert with backend message; re-enable; popover stays open"]
    end
    subgraph COMPARE["toggleCompare(number)"]
        C1(["Compare"]) --> C2{"already expanded?"}
        C2 -->|yes| C3(["collapse; aria-expanded false"])
        C2 -->|no| C4{"already loaded?"}
        C4 -->|yes| C5(["expand with cached summary"])
        C4 -->|no| C6["getRevisionDiff(n, current) and getRevisionVerification(n)"]
        C6 --> C7{"result"}
        C7 -->|ok| C8["DiffSummary"]
        C7 -->|error| C9["inline error in that row; other rows and Restore work"]
    end
    r61[["WEB-FRONTEND-061"]]
    r62[["WEB-FRONTEND-062"]]
    r63[["WEB-FRONTEND-063"]]
    r64[["WEB-FRONTEND-064"]]
    O11 -.->|"WEB-FRONTEND-061<br/>S1 All six statuses are visible with distinct shapes"| r61
    O5 -.->|"WEB-FRONTEND-061<br/>S2 Revisions newest first, actions"| r61
    O13 -.->|"WEB-FRONTEND-061<br/>S2 history link only with a handler"| r61
    O7 -.->|"WEB-FRONTEND-061<br/>S3 Loading line"| r61
    O6 -.->|"WEB-FRONTEND-061<br/>S3 error line with Retry"| r61
    O2 -.->|"WEB-FRONTEND-062<br/>S1 focus enters the dialog"| r62
    K3 -.->|"WEB-FRONTEND-062<br/>S1 Tab is trapped"| r62
    K2 -.->|"WEB-FRONTEND-062<br/>S1 Escape closes and returns focus"| r62
    K4 -.->|"WEB-FRONTEND-062<br/>S2 Outside press closes"| r62
    R4 -.->|"WEB-FRONTEND-063<br/>S1 A successful restore"| r63
    R5 -.->|"WEB-FRONTEND-063<br/>S2 A failed restore keeps everything as it was"| r63
    C8 -.->|"WEB-FRONTEND-064<br/>S1 Compare shows counts and verdict"| r64
    C9 -.->|"WEB-FRONTEND-064<br/>S2 Compare failure is local"| r64
```

## `PartsLayer` (parts/PartsLayer.tsx)

```mermaid
flowchart TD
    A(["PartsLayer(open, onClose, parts, selectedId, hiddenIds, verification, handlers)"]) --> B["open is owned by App; the viewport's Parts list button toggles it"]
    B --> E{"open?"}
    E -->|no| F(["nothing rendered"])
    E -->|yes| G["PartsPanel with onClose"]
    G --> H{"Escape (document, capture)"}
    H --> I["stopPropagation so the selection is not cleared; onClose; focus the element that opened the panel"]
    r70[["WEB-FRONTEND-070"]]
    B -.->|"WEB-FRONTEND-070<br/>toggled from the viewport's Parts list button, not a permanent panel"| r70
    I -.->|"WEB-FRONTEND-070<br/>Esc closes the panel and keeps the selection: no scenario"| r70
```

## `PartsPanel` (parts/PartsPanel.tsx)

```mermaid
flowchart TD
    A(["PartsPanel(parts, selectedId, hiddenIds, verification, handlers)"]) --> B{"verification present and not stale?"}
    B -->|no| C["report = null: no row is marked"]
    B -->|yes| D["report = verification.report"]
    C --> E["rows: one per part"]
    D --> E
    E --> F["active row = focused, else selected, else first: tab stop 0, others -1"]
    E --> G{"failing required checks naming this part?"}
    G -->|yes| H["one issue per check: FAIL shape + label + check id"]
    G -->|no| I["'No issues found'"]
    E --> J["row button: name, id, kind, material; aria-current when selected"]
    J --> K{"key"}
    K -->|"ArrowDown, ArrowUp, Home, End"| L["clamp index; focus that row; onSelect(id)"]
    K -->|"Enter or click"| M["onSelect(id)"]
    K -->|"other"| N["ignored"]
    E --> O["visibility toggle aria-pressed: onToggleHidden"]
    E --> P["lock toggle aria-pressed = part.locked: onToggleLock(id, not locked)"]
    P --> Q{"promise result"}
    Q -->|ok| R["revision adopted by the app; pressed state follows part.locked"]
    Q -->|"ApiError with status"| S["role=alert with the backend message; toggle unchanged"]
    Q -->|"network or other"| T["role=alert 'Could not change the lock'; toggle unchanged"]
    r70[["WEB-FRONTEND-070"]]
    J -.->|"WEB-FRONTEND-070<br/>S1 Rows show the parts and stay in sync"| r70
    L -.->|"WEB-FRONTEND-070<br/>S2 Keyboard navigation"| r70
    M -.->|"WEB-FRONTEND-070<br/>S2 Enter selects the focused part"| r70
    H -.->|"WEB-FRONTEND-070<br/>S3 A failing check marks its part"| r70
    C -.->|"WEB-FRONTEND-070<br/>S3 stale reports mark no row"| r70
    O -.->|"WEB-FRONTEND-070<br/>S4 Visibility toggle"| r70
    R -.->|"WEB-FRONTEND-070<br/>S5 Lock toggle uses the endpoint"| r70
    S -.->|"WEB-FRONTEND-070<br/>S5 failure shows an alert"| r70
```

## `suggestLocks` (parts/suggestLocks.ts)

```mermaid
flowchart TD
    A(["suggestLocks(message, parts)"]) --> B{"keep phrase matches: keep, leave, don't or do not move/change, unchanged, fixed?"}
    B -->|no| C(["[]"])
    B -->|yes| D["unique @P-nnn mentions in order"]
    D --> E["keep ids that exist in parts and are not locked"]
    E --> F(["ids, possibly empty"])
    r72[["WEB-FRONTEND-072"]]
    C -.->|"WEB-FRONTEND-072<br/>S1 keep the legs gives []"| r72
    F -.->|"WEB-FRONTEND-072<br/>S1 locked part dropped, unmentioned parts ignored"| r72
```

## `LockSuggestion` (parts/LockSuggestion.tsx)

```mermaid
flowchart TD
    A(["LockSuggestion(ids, onLock, onDismiss)"]) --> B["section 'Lock suggestion': 'Lock P-010, P-011?' + Lock and No buttons"]
    B --> C{"button"}
    C -->|"Lock"| D["busy; onLock(ids)"]
    D --> E{"result"}
    E -->|ok| F(["parent clears the suggestion"])
    E -->|error| G["role=alert 'Could not change the lock'; buttons re-enabled; suggestion stays"]
    C -->|"No"| H(["onDismiss"])
    r72[["WEB-FRONTEND-072"]]
    F -.->|"WEB-FRONTEND-072<br/>S2 Lock calls lockPart per part and the suggestion disappears"| r72
    H -.->|"WEB-FRONTEND-072<br/>S2 No dismisses without lockPart"| r72
```

## `waitingQuestion` (ask/AskCard.tsx)

```mermaid
flowchart TD
    A(["waitingQuestion(run)"]) --> B{"run.status is running?"}
    B -->|no| C(["null"])
    B -->|yes| D{"a step named ask_user with status running?"}
    D -->|no| C
    D -->|yes| E{"input.question is a string?"}
    E -->|no| C
    E -->|yes| F(["question; options = string entries of input.options; preview = previewParts(input.preview), invalid entries dropped"])
    r80[["WEB-FRONTEND-080"]]
    C -.->|"WEB-FRONTEND-080<br/>S3 Only a running question shows a card"| r80
    F -.->|"WEB-FRONTEND-080<br/>S1 question and options"| r80
    r81[["WEB-FRONTEND-081"]]
    F -.->|"WEB-FRONTEND-081<br/>S1 the preview parts of an open question"| r81
    C -.->|"WEB-FRONTEND-081<br/>S2 no preview once the step finished"| r81
```

## `AskCard` and `Question` (ask/AskCard.tsx)

```mermaid
flowchart TD
    A(["AskCard(run, api)"]) --> B{"waitingQuestion(run)?"}
    B -->|null| C(["no card"])
    B -->|question| D["Question keyed by step id: fresh card for a second question"]
    D --> E["role=group labelled by the question; polite 'The agent has a question'; one button per option; text field + Send answer"]
    E --> F{"free text blank?"}
    F -->|yes| G["Send answer disabled"]
    F -->|no| H["Send answer enabled"]
    E --> SK["Propose it yourself button"]
    SK --> I
    E --> PV{"preview has parts?"}
    PV -->|yes| PV1["note 'A preview is shown in the model.'"]
    E --> I{"answer chosen (option, text or __skip__)"}
    H --> I
    I --> J["state pending: whole card disabled; answerQuestion(runId, answer)"]
    J --> K{"result"}
    K -->|ok| L["state sent: stays disabled with 'Answer sent.' until the step finishes"]
    K -->|"ApiError with status"| M["role=alert with backend message; card enabled again"]
    K -->|"network or other"| N["role=alert 'Could not send the answer'; card enabled again"]
    r80[["WEB-FRONTEND-080"]]
    C -.->|"WEB-FRONTEND-080<br/>S3 no card for a finished step"| r80
    G -.->|"WEB-FRONTEND-080<br/>S2 Blank text cannot be sent"| r80
    J -.->|"WEB-FRONTEND-080<br/>S1 Options and text answer the question"| r80
    M -.->|"WEB-FRONTEND-080<br/>S2 failures stay on the card"| r80
    SK -.->|"WEB-FRONTEND-080<br/>S4 Propose it yourself skips the questions"| r80
    r81[["WEB-FRONTEND-081"]]
    PV1 -.->|"WEB-FRONTEND-081<br/>S1 preview note on the card"| r81
```

## `pruneSelection` (viewport/pruneSelection.ts)

```mermaid
flowchart TD
    A(["pruneSelection(parts, selectedId)"]) --> B{"selectedId set and present in parts?"}
    B -->|yes| C(["keep selection"])
    B -->|no| D(["null: selection cleared"])
    r10[["WEB-FRONTEND-010"]]
    D -.->|"WEB-FRONTEND-010<br/>S3 Selection pruned on new revision"| r10
    C -.->|"WEB-FRONTEND-010<br/>S2 selection kept as message context"| r10
```

## `partToMesh` (viewport/partToMesh.ts)

```mermaid
flowchart TD
    A(["partToMesh(part)"]) --> B["size, position: mm divided by 1000"]
    A --> C["rotation: degrees to radians"]
    A --> D{"taper_ratio set?"}
    D -->|yes| E["taper = taper_ratio"]
    D -->|no| F["taper = 1"]
    A --> G{"locked set?"}
    G -->|yes| H["locked = part.locked"]
    G -->|no| I["locked = false"]
    A --> J(["MeshSpec with kind and colour"])
    r9[["WEB-FRONTEND-009"]]
    r71[["WEB-FRONTEND-071"]]
    J -.->|"WEB-FRONTEND-009<br/>S1 Part to mesh mapping"| r9
    E -.->|"WEB-FRONTEND-009<br/>S4 Kinds map to shapes"| r9
    F -.->|"WEB-FRONTEND-009<br/>S4 plain part has taper 1"| r9
    H -.->|"WEB-FRONTEND-071<br/>S1 Mesh spec carries locked"| r71
    I -.->|"WEB-FRONTEND-071<br/>S1 unlocked part has locked false"| r71
```

## viewport/useRevisionTransition.ts

```mermaid
flowchart TD
    A(["useRevisionTransition(layer, reducedMotion)"]) --> B{"layer !== to (identity)?"}
    B -->|no| C(["return to, no transition"])
    B -->|yes| D{"reducedMotion?"}
    D -->|yes| E["swap immediately, from = null, progress 1"]
    D -->|no| F["from = old layer; progress 0 -> 1 via tick(deltaMs) / 300 ms"]
    F --> G{"progress >= 1?"}
    G -->|no| F
    G -->|yes| H(["from = null"])
    E --> I(["to = new layer"])
    H --> I
    F -.->|"WEB-FRONTEND-113\nScenario S1: opacity follows the transition"| R113[[WEB-FRONTEND-113]]
    E -.->|"WEB-FRONTEND-015\nScenario S3: reduced motion swaps instantly"| R15[[WEB-FRONTEND-015]]
```

## viewport/modelCache.ts — `loadRevisionModel`, `cloneModel`

```mermaid
flowchart TD
    A(["loadRevisionModel(projectId, number, fetchFn)"]) --> B{"cache has project:number?"}
    B -->|yes| C(["return the cached promise (no request)"])
    B -->|no| D["fetchModel: GET /api/projects/{id}/revisions/{n}/model.glb"]
    D --> E{"response.ok?"}
    E -->|"no (503: no kernel)"| F["null"]
    E -->|yes| G["GLTFLoader.parse(arrayBuffer)"]
    G --> H{"parse or network error?"}
    H -->|yes| F
    H -->|no| I["scene Group: top-level nodes named by part id"]
    F --> J["cache entry deleted: next call retries"]
    F --> K(["null"])
    I --> L(["Group, stays cached"])
    X(["cloneModel(root)"]) --> Y["root.clone(true); every mesh material cloned"]
    Y --> Z(["private copy: highlight / opacity never reach the cache"])
    I -.->|"WEB-FRONTEND-110\nScenario S1: a backend GLB parses into part-named nodes"| R110[[WEB-FRONTEND-110]]
    C -.->|"WEB-FRONTEND-112\nScenario S1: one fetch per project and revision"| R112[[WEB-FRONTEND-112]]
    J -.->|"WEB-FRONTEND-112\nScenario S2: failures are retried"| R112
    F -.->|"WEB-FRONTEND-111\nScenario S1: 503 falls back to boxes"| R111[[WEB-FRONTEND-111]]
    H -.->|"GAP: network / parse failure has no scenario"| GAP1[[gap]]
    Z -.->|"WEB-FRONTEND-112\n(clone requirement text; no dedicated scenario)"| R112
```

## viewport/useRevisionModel.ts and ModelLayer.tsx

```mermaid
flowchart TD
    A(["ModelLayer(layer, loadModel, scene props)"]) --> B["useRevisionModel(projectId, revisionNumber)"]
    B --> C{"project id and revision number given?"}
    C -->|no| D["model = null"]
    C -->|yes| E["effect: load(projectId, number)"]
    E --> F{"resolved model and key still current?"}
    F -->|"stale key (unmounted or other revision)"| G["result dropped"]
    F -->|"model null (503 / failure)"| D
    F -->|"model ready"| H["state {key, model}"]
    D --> I(["PartsScene: boxes from the parts JSON"])
    H --> J(["GlbScene: the revision's GLB"])
    I -.->|"WEB-FRONTEND-111\nScenario S1: 503 falls back to boxes silently"| R111[[WEB-FRONTEND-111]]
    I -.->|"WEB-FRONTEND-111\nScenario S2: boxes while loading"| R111
    J -.->|"WEB-FRONTEND-111\nScenario S2: GLB when ready"| R111
    G -.->|"GAP: superseded load result has no scenario"| GAP2[[gap]]
```

## viewport/Viewport.tsx — `Viewport`

```mermaid
flowchart TD
    A(["Viewport(parts, selectedId, handlers, projectId, revisionNumber, optional onToggleLock / onTogglePartsList, alsoHidden)"]) --> B["useRevisionTransition(layer): to / from layers"]
    B --> C["ModelLayer(to, interactive) + ModelLayer(from, fading out) inside Canvas"]
    A --> S{"selection ended while isolating?"}
    S -->|yes| S1["isolatedId cleared"]
    A --> H{"hidden set"}
    H -->|isolatedId| H1["every other part hidden"]
    H -->|else| H2["hiddenIds (H key)"]
    A --> T{"tool"}
    T -->|select| T1["click selects; background click clears"]
    T -->|"orbit / pan"| T2["clicks neither select nor clear"]
    T -->|measure| T3["surface points: second point -> distance; third restarts"]
    A --> GH{"ghostsFor(preview, diffOverlay)"}
    GH -->|"diff overlay shown"| GH1["no ghost"]
    GH -->|"preview has parts"| GH2["PreviewScene: translucent dashed ghosts next to the model (WEB-FRONTEND-081.S1, S3)"]
    A --> P{"parts empty and no ghost?"}
    P -->|yes| P1["empty-state text; explode slider hidden"]
    P -->|no| P2["Toolbar, ViewControls, ExplodeSlider"]
    A --> R{"revisionError?"}
    R -->|yes| R1["role=alert: revision failed, previous scene stays"]
    A --> Q{"selected part in to?"}
    Q -->|yes| Q1["SelectionCard: Ask / Isolate / Lock or Unlock (lock only with a handler; Viewport passes the wanted state, L toggles the selected part)"]
    A --> K{"document keydown"}
    K -->|"modifier, or focus in a text field"| K0(["ignored"])
    K -->|"mapped key, shortcuts off"| K1(["only Esc and ? act"])
    K -->|"mapped key, shortcuts on"| K2["run(action): tool / fit / isolate / hide / lock / view / help / clear"]
    K2 --> K3{"action = clear"}
    K3 -->|"help open"| K4["close help"]
    K3 -->|"measure pending"| K5["cancel the pick"]
    K3 -->|"selection set"| K6["onClear()"]
    A --> G{"keydown on the focused region itself"}
    G -->|"arrows"| G1["rig.orbit (Shift: rig.pan)"]
    G -->|"+ / -"| G2["rig.zoom"]
    G -->|Tab / Shift+Tab| G3{"next visible part exists?"}
    G3 -->|yes| G4["select it; in Measure show the gap to the previous part"]
    G3 -->|"no (past the ends)"| G5(["default Tab: focus leaves the viewport"])
    T1 -.->|"WEB-FRONTEND-010\nScenario S1: click selects, click away clears"| R10[[WEB-FRONTEND-010]]
    T3 -.->|"WEB-FRONTEND-120\nScenario S4: measure distance"| R120[[WEB-FRONTEND-120]]
    T2 -.->|"GAP: orbit / pan click-ignoring has no scenario"| GAP3[[gap]]
    P1 -.->|"WEB-FRONTEND-009\nScenario S2: empty state"| R9[[WEB-FRONTEND-009]]
    R1 -.->|"WEB-FRONTEND-009\nScenario S3: failed revision keeps previous scene"| R9
    P2 -.->|"WEB-FRONTEND-120\nScenario S1: toolbar modes; Fit is an action"| R120
    P2 -.->|"WEB-FRONTEND-121\nScenario S1-S3: views, zoom, appearance, parts-list slot"| R121[[WEB-FRONTEND-121]]
    P2 -.->|"WEB-FRONTEND-122\nScenario S3: reduced-motion steps, valuetext"| R122[[WEB-FRONTEND-122]]
    H1 -.->|"WEB-FRONTEND-123\nScenario S1: Isolate shows only the selected part"| R123[[WEB-FRONTEND-123]]
    Q1 -.->|"WEB-FRONTEND-123\nScenario S2: Lock is a supplied slot (Unlock for a locked part)"| R123
    Q1 -.->|"WEB-FRONTEND-020\nScenario S1: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    K0 -.->|"WEB-FRONTEND-125\nScenario S2: ignored in text fields"| R125[[WEB-FRONTEND-125]]
    K1 -.->|"WEB-FRONTEND-125\nScenario S3: help overlay can disable shortcuts"| R125
    G1 -.->|"WEB-FRONTEND-125\nScenario S4: keyboard navigation of the focused viewport"| R125
    G4 -.->|"WEB-FRONTEND-125\nScenario S4: Tab walks the parts"| R125
    K5 -.->|"WEB-FRONTEND-120\n(Esc cancels a pending pick; no dedicated scenario)"| R120
    K2 -.->|"GAP: H hide / show-all and I / L key wiring have no scenario"| GAP3
    G5 -.->|"GAP: Tab past the ends has no scenario"| GAP3
    C -.->|"WEB-FRONTEND-113\nScenario S1: cross-fade layers"| R113[[WEB-FRONTEND-113]]
```

## viewport/shortcuts.ts, cameraMath.ts, measure.ts, explode.ts — pure helpers

```mermaid
flowchart TD
    A(["shortcutAction(key, hasLock)"]) --> B{"key"}
    B -->|"v / f / i / h"| C["tool select / fit / isolate / hide"]
    B -->|l| D{"hasLock?"}
    D -->|yes| D1["lock"]
    D -->|no| D2(["null"])
    B -->|"1 to 6"| E["view front, back, left, right, top, bottom"]
    B -->|"Escape / ?"| F["clear / help"]
    B -->|other| G(["null"])
    M(["mouseButtonsFor(tool)"]) --> N{"tool"}
    N -->|"select / orbit"| N1["LEFT rotate"]
    N -->|pan| N2["LEFT pan"]
    N -->|measure| N3["LEFT none"]
    N1 --> N4(["MIDDLE dolly, RIGHT pan"])
    N2 --> N4
    N3 --> N4
    FC(["fitCamera(parts, fov)"]) --> FD{"parts empty?"}
    FD -->|yes| FE(["default target and distance 3"])
    FD -->|no| FF(["target = bounds centre; distance from the bounding sphere, clamped 0.2 to 20"])
    X(["explodeOffsets(parts, factor)"]) --> Y["centre = middle of the position bounds"]
    Y --> Z(["(position - centre) * factor per part; factor 0 gives exact zeros"])
    P(["distanceMm / partGapMm"]) --> Q["point distance, or bounding-box gap (0 when touching), rounded to 0.1 mm"]
    C -.->|"WEB-FRONTEND-125\nScenario S1: shortcut mapping"| R125[[WEB-FRONTEND-125]]
    D2 -.->|"WEB-FRONTEND-125\nScenario S1: lock needs a handler"| R125
    E -.->|"WEB-FRONTEND-125\nScenario S1: 1 to 6 are views"| R125
    N4 -.->|"WEB-FRONTEND-120\nScenario S2: mouse mapping per mode"| R120[[WEB-FRONTEND-120]]
    FF -.->|"WEB-FRONTEND-120\nScenario S3: fit frames the parts"| R120
    FE -.->|"WEB-FRONTEND-120\nScenario S3: no parts gives a default"| R120
    Q -.->|"WEB-FRONTEND-120\nScenario S4: measure distance"| R120
    Z -.->|"WEB-FRONTEND-122\nScenario S1-S2: zero offsets, vector from the centre"| R122[[WEB-FRONTEND-122]]
```

## viewport/GlbScene.tsx

```mermaid
flowchart TD
    A(["GlbScene(model, selectedId, onSelect, onClear, opacity, interactive, offsetsMm, hiddenIds, wireframe, ...)"]) --> B["nodes = cloneModel(model).children, captured once"]
    B --> C["effects: material opacity / transparent, wireframe, node.position = explode offset"]
    B --> D["render a primitive per node not in hiddenIds"]
    D --> E{"interactive?"}
    E -->|no| F(["no handlers: clicks ignored"])
    E -->|yes| G{"pointer event on a node"}
    G -->|click| H["surface point reported; onSelect(node.name)"]
    G -->|doubleClick, onFocusPart given| I["onFocusPart(node.name)"]
    G -->|pointerOver / Out| J["hoveredId set / cleared"]
    G -->|"pointerMissed (background)"| K["onClear()"]
    D --> L{"node is selected / hovered?"}
    L -->|selected| M["Edges selection colour, 3 px"]
    L -->|hovered| N["Edges hover colour, 1 px"]
    L -->|neither| O["no outline"]
    D --> LK{"node in lockedIds (ModelLayer: parts with locked)?"}
    LK -->|yes| LK1["LockMark: dashed --lock outline + padlock above the node's top centre (measured before explode)"]
    LK -->|no| LK2["no lock mark"]
    LK1 -.->|"WEB-FRONTEND-071\nScenario S3: a locked GLB node is outlined"| R071[[WEB-FRONTEND-071]]
    H -.->|"WEB-FRONTEND-110\nScenario S2: clicking a node selects its part"| R110[[WEB-FRONTEND-110]]
    K -.->|"WEB-FRONTEND-110\nScenario S2: clicking away clears"| R110
    M -.->|"WEB-FRONTEND-110\nScenario S3: hover and selection outlines"| R110
    N -.->|"WEB-FRONTEND-110\nScenario S3: hover and selection outlines"| R110
    C -.->|"WEB-FRONTEND-113\nScenario S1: opacity reaches the materials"| R113[[WEB-FRONTEND-113]]
    F -.->|"WEB-FRONTEND-113\nScenario S1: non-interactive scene ignores clicks"| R113
    I -.->|"WEB-FRONTEND-124\nScenario S2: double-click focuses the part"| R124[[WEB-FRONTEND-124]]
    D -.->|"WEB-FRONTEND-123\nScenario S1: hidden parts are not drawn"| R123[[WEB-FRONTEND-123]]
    C -.->|"WEB-FRONTEND-122\nScenario S1: zero offsets equal assembled"| R122[[WEB-FRONTEND-122]]
    C -.->|"WEB-FRONTEND-121\nScenario S2: wireframe materials"| R121[[WEB-FRONTEND-121]]
```

## viewport/PartsScene.tsx

```mermaid
flowchart TD
    A(["PartsScene(parts, selectedId, onSelect, onClear, opacity, interactive, offsetsMm, hiddenIds, wireframe, ...)"]) --> B["drop parts in hiddenIds"]
    B --> C["partToMesh(part): size, position + offset / 1000, rotation, colour"]
    C --> D{"interactive?"}
    D -->|no| E(["no handlers (outgoing cross-fade layer)"])
    D -->|yes| F{"pointer event on a mesh"}
    F -->|click| G["surface point reported; onSelect(part.id)"]
    F -->|doubleClick, onFocusPart given| H["onFocusPart(part.id)"]
    F -->|"pointerMissed (background)"| I["onClear()"]
    C --> J{"part is selected?"}
    J -->|yes| K["Edges selection outline"]
    J -->|no| L["no outline"]
    C --> LK{"mesh.locked?"}
    LK -->|yes| LK1["LockMark: dashed --lock outline + padlock above the shape"]
    LK -->|no| LK2["no lock mark"]
    LK1 -.->|"WEB-FRONTEND-071\nScenario S1: mesh spec carries the lock; kindsScene draws it"| R071[[WEB-FRONTEND-071]]
    C -.->|"WEB-FRONTEND-009\nScenario S1: part to mesh mapping"| R9[[WEB-FRONTEND-009]]
    C -.->|"WEB-FRONTEND-009\nScenario S2: one mesh per part"| R9
    G -.->|"WEB-FRONTEND-010\nScenario S1: click selects"| R10[[WEB-FRONTEND-010]]
    I -.->|"WEB-FRONTEND-010\nScenario S1: click away clears"| R10
    K -.->|"WEB-FRONTEND-010\nScenario S1: selected part outlined"| R10
    G -.->|"WEB-FRONTEND-111\nScenario S1: boxes select by part id"| R111[[WEB-FRONTEND-111]]
    C -.->|"WEB-FRONTEND-122\nScenario S1: zero offsets equal assembled"| R122[[WEB-FRONTEND-122]]
    B -.->|"WEB-FRONTEND-123\nScenario S1: Isolate draws only the selected part"| R123[[WEB-FRONTEND-123]]
    H -.->|"WEB-FRONTEND-124\nScenario S2: double-click focuses the part"| R124[[WEB-FRONTEND-124]]
```

## viewport/SelectionCard.tsx

```mermaid
flowchart TD
    A(["SelectionCard(part, onClear, onAsk, isolated, onIsolate, onToggleLock)"]) --> B["name, id in monospace, material, size in mm"]
    A --> C["close button: onClear"]
    A --> D{"onAsk given?"}
    D -->|yes| E["'Ask about this' button"]
    D -->|no| F["no button"]
    A --> G{"onIsolate given?"}
    G -->|yes| H["Isolate toggle, aria-pressed = isolated"]
    A --> L0{"part.locked?"}
    L0 -->|yes| L1["'Locked' label with a padlock"]
    A --> I{"onToggleLock given?"}
    I -->|yes| J["Lock button, or Unlock for a locked part: onToggleLock(!part.locked)"]
    I -->|no| K["no Lock button"]
    B -.->|"WEB-FRONTEND-010\nScenario S1: card shows the part details"| R10[[WEB-FRONTEND-010]]
    E -.->|"WEB-FRONTEND-020\nScenario S1: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    H -.->|"WEB-FRONTEND-123\nScenario S1: Isolate"| R123[[WEB-FRONTEND-123]]
    J -.->|"WEB-FRONTEND-123\nScenario S2: Lock only with a handler"| R123
    K -.->|"WEB-FRONTEND-123\nScenario S2: Lock absent without a handler"| R123
    J -.->|"WEB-FRONTEND-071\nScenario S2: Lock and Unlock"| R071[[WEB-FRONTEND-071]]
    L1 -.->|"WEB-FRONTEND-071\nScenario S2: Locked label"| R071
```

## components/Chat/format.ts — `groupPhases`, `phaseSummary`

```mermaid
flowchart TD
    A(["groupPhases(steps)"]) --> B["key = step.phase, else verify for a check and design for anything else"]
    B --> C{"same key as the previous group?"}
    C -->|yes| D["append to that group"]
    C -->|no| E["start a new group"]
    D --> F["group status: any error -> error; else any running -> running; else ok"]
    E --> F
    F --> G(["ordered phase groups"])
    S(["phaseSummary(phase, decisions)"]) --> T{"a step with a recorded decision?"}
    T -->|yes| U["first sentence of that decision text (whole text if no sentence end)"]
    T -->|no| V["summarize(last step output)"]
    B -.->|"WEB-FRONTEND-101\nScenario S2: phase-less steps fall back"| R101[[WEB-FRONTEND-101]]
    G -.->|"WEB-FRONTEND-101\nScenario S1: groups in order of recorded phase"| R101
    G -.->|"WEB-FRONTEND-100\nScenario S3: same grouping after replay"| R100[[WEB-FRONTEND-100]]
    U -.->|"WEB-FRONTEND-133\nScenario S1: completed phase is one line"| R133[[WEB-FRONTEND-133]]
    V -.->|"GAP: fallback summary (no decision) has no scenario"| GAP4[[gap]]
```

## components/Chat — `Chat`, `RunEntry`, `RunCard`, `PhaseSection`, `RunOutcome`, `StepLine`

```mermaid
flowchart TD
    A(["Chat(transcript, feed, related, onViewTrace)"]) --> H0["header: title + read-only mode label"]
    A --> H1{"related prop given?"}
    H1 -->|yes| H2["Related strip: requirement / reference count buttons"]
    H1 -->|no| H3["nothing rendered"]
    A --> B{"item kind"}
    B -->|user| D["UserMessage"]
    B -->|run| F["RunEntry -> RunCard"]
    F --> G["StatusBadge(status)"]
    F --> PS["PhaseSection per phase group"]
    PS --> O{"phase.status != ok, or last phase of a running run?"}
    O -->|yes| O1["expanded"]
    O -->|no| O2["collapsed: status icon, used kind icons, one-sentence summary"]
    PS --> O3{"user toggled?"}
    O3 -->|yes| O4["manual state wins"]
    PS --> H["StepLine each: summarize(output), duration"]
    H --> V{"isVerificationStep(step)?"}
    V -->|yes| W["VerdictPill(report.verdict); never stale"]
    V -->|no| X["no pill"]
    F --> FT["footer: icon legend (six kinds)"]
    FT --> TL{"onViewTrace given?"}
    TL -->|yes| TL1["View trace button"]
    TL -->|no| TL2["no link"]
    F --> I{"run failed with error?"}
    I -->|yes| J["role=alert with the error class name"]
    F --> AM["AssistantMessage"]
    F --> RO{"RunOutcome: run still running?"}
    RO -->|yes| RO0(["nothing"])
    RO -->|no| RO1["latest finished verify_design report"]
    RO1 --> RO2{"report present?"}
    RO2 -->|"PASS and not stale"| RO3["'Verified'"]
    RO2 -->|"REPAIR / INCONCLUSIVE / stale"| RO4["'Not fully verified'"]
    RO2 -->|none| RO5["no verification label"]
    RO1 --> RO6{"revision created and no evaluated strength check?"}
    RO6 -->|yes| RO7["'Strength analysis was not run.'"]
    A --> N{"run produced no text?"}
    N -->|yes| N1["card only, no assistant bubble"]
    H -.->|"WEB-FRONTEND-006\nScenario S1: header and step lines"| R6[[WEB-FRONTEND-006]]
    J -.->|"WEB-FRONTEND-006\nScenario S2: errors stay expanded and announced"| R6
    D -.->|"WEB-FRONTEND-008\nScenario: transcript order"| R8[[WEB-FRONTEND-008]]
    N1 -.->|"WEB-FRONTEND-008\nScenario: run without text"| R8
    W -.->|"WEB-FRONTEND-032\nScenario S1-S2: pill beside the summary"| R32[[WEB-FRONTEND-032]]
    X -.->|"WEB-FRONTEND-032\nScenario S3: no pill for other steps"| R32
    H0 -.->|"WEB-FRONTEND-130\nScenario S1: mode label is read-only"| R130[[WEB-FRONTEND-130]]
    H2 -.->|"WEB-FRONTEND-130\nScenario S2: Related strip only when supplied"| R130
    FT -.->|"WEB-FRONTEND-132\nScenario S1: legend and optional View trace"| R132[[WEB-FRONTEND-132]]
    O2 -.->|"WEB-FRONTEND-133\nScenario S1: completed phase is one line"| R133[[WEB-FRONTEND-133]]
    O1 -.->|"WEB-FRONTEND-133\nScenario S2: failures and the current phase stay open"| R133
    O4 -.->|"WEB-FRONTEND-133\nScenario S2: manual toggle collapses them"| R133
    RO3 -.->|"WEB-FRONTEND-134\nScenario S1: Verified only when the gate said so"| R134[[WEB-FRONTEND-134]]
    RO4 -.->|"WEB-FRONTEND-134\nScenario S1: REPAIR shows Not fully verified"| R134
    RO7 -.->|"WEB-FRONTEND-134\nScenario S2: strength not run"| R134
    PS -.->|"WEB-FRONTEND-101\nScenario S1: phase groups in order"| R101[[WEB-FRONTEND-101]]
    RO0 -.->|"GAP: running run and stale PASS (Not fully verified) have no scenario"| GAP5[[gap]]
```

## `AssistantMessage` (components/Chat/AssistantMessage.tsx)

```mermaid
flowchart TD
    A(["AssistantMessage(run)"]) --> B{"run.messageOrder empty?"}
    B -->|yes| C(["null: no bubble"])
    B -->|no| D["aria-live polite region, one paragraph per message id: delta text or final text"]
    r8[["WEB-FRONTEND-008"]]
    C -.->|"WEB-FRONTEND-008<br/>S4 A run without assistant text"| r8
    D -.->|"WEB-FRONTEND-008<br/>S1 Streaming answer: same element, final text replaces deltas"| r8
```

## components/Chat/Composer.tsx

```mermaid
flowchart TD
    A(["Composer(onSend, onStop, sending, running, alert, chip, draft)"]) --> B{"draft is a new object?"}
    B -->|yes| B1["text = draft.text, focus the input"]
    B -->|no| B2["keep text"]
    B1 --> C
    B2 --> C["canSend = text.trim() && !busy && !running"]
    C --> D{"Enter without Shift?"}
    D -->|yes| E{"canSend and no submit in flight?"}
    D -->|"Shift+Enter"| F["newline"]
    E -->|yes| G["onSend(text.trim()); clear only if it returned true"]
    E -->|no| H(["ignore"])
    A --> I{"running?"}
    I -->|yes| J["Stop button"]
    J --> J1["onStop(); stopping = true"]
    J1 --> J2["role=status region reads 'Stopping...'"]
    A --> J3{"run ended while stopping?"}
    J3 -->|yes| J4["stopping reset, region empty"]
    A --> K{"alert / chip?"}
    K -->|alert| L["role=alert message"]
    K -->|chip| M["removable chip '@id name'"]
    G -.->|"WEB-FRONTEND-003\nScenario: send, clear on success, keep draft on failure"| R3[[WEB-FRONTEND-003]]
    H -.->|"WEB-FRONTEND-003\nScenario: locked while run in flight"| R3
    B1 -.->|"WEB-FRONTEND-020\nScenario S1: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    M -.->|"WEB-FRONTEND-010\nScenario S2: selection becomes message context"| R10[[WEB-FRONTEND-010]]
    J2 -.->|"WEB-FRONTEND-131\nScenario S1: Stop announces"| R131[[WEB-FRONTEND-131]]
    J -.->|"WEB-FRONTEND-014\nScenario S1: Stop cancels the run"| R14[[WEB-FRONTEND-014]]
    J4 -.->|"GAP: stopping reset when the run ends has no scenario"| GAP6[[gap]]
```

## `Welcome` (components/Chat/Welcome.tsx)

```mermaid
flowchart TD
    A(["Welcome(onPick)"]) --> B["region 'Getting started': lead, scope line, 'try' line"]
    B --> C["list of three example buttons, text from the catalog"]
    C --> D{"example activated"}
    D --> E["onPick(example text): composer filled and focused, nothing sent"]
    r40[["WEB-FRONTEND-040"]]
    r41[["WEB-FRONTEND-041"]]
    r43[["WEB-FRONTEND-043"]]
    B -.->|"WEB-FRONTEND-040<br/>S1 Empty chat shows the welcome"| r40
    E -.->|"WEB-FRONTEND-041<br/>S1 Example fills the composer without sending; S2 works while no-key"| r41
    C -.->|"WEB-FRONTEND-043<br/>S1 Buttons are reachable and large enough"| r43
```

## components/StepDrawer.tsx — `StepDrawer`, `relatedPartIds`

```mermaid
flowchart TD
    A(["StepDrawer(step, events, trigger, onClose, runId, decisions, revisions, partIds, handlers)"]) --> B["focus the panel; cleanup refocuses trigger"]
    B --> C{"Escape or close button?"}
    C -->|yes| E["onClose; focus returns to the step line"]
    B --> F{"tab"}
    F -->|raw| G["events filtered by step id as JSON"]
    F -->|details| H["status and duration facts"]
    H --> SH{"related part in the displayed revision, and onShowIn3D given?"}
    SH -->|yes| SH1["'Show in 3D' -> onShowIn3D(first existing part)"]
    SH -->|no| SH2["no button"]
    H --> TR{"runId and onOpenTrace / onOpenInspector given?"}
    TR -->|yes| TR1["'Open in Trace' / 'Run Inspector' buttons with run id and step id"]
    TR -->|no| TR2["not rendered"]
    H --> W{"step.decisionId resolves to a decision?"}
    W -->|yes| W1["'Why' heading + decision text"]
    W -->|no| W2["no Why section, no heading"]
    H --> I{"isVerificationStep(step)?"}
    I -->|yes| J["ChecksList(report)"]
    I -->|no| K["no checks section"]
    H --> KD{"step.kind"}
    KD -->|code| KD1["Code (input.code) and Diff (output.diff), each only if a non-empty string"]
    KD -->|skill| KD2["Skill excerpt (output.excerpt) if a non-empty string"]
    KD -->|"tool / check / plan / ask"| KD3["no extra section"]
    H --> L["input, output and error blocks"]
    R0(["relatedPartIds(step, revisions)"]) --> R1{"a revision created by this step?"}
    R1 -->|yes| R2["its partsChanged"]
    R1 -->|no| R3a["output.part_ids, else output.part_id and input.part_id"]
    G -.->|"WEB-FRONTEND-007\nScenario S1: Raw tab"| R7[[WEB-FRONTEND-007]]
    E -.->|"WEB-FRONTEND-007\nScenario S2: Escape closes and restores focus"| R7
    J -.->|"WEB-FRONTEND-033\nScenario S1: checks listed in report order"| R33[[WEB-FRONTEND-033]]
    K -.->|"WEB-FRONTEND-033\nScenario S2: other steps keep the old drawer"| R33
    W1 -.->|"WEB-FRONTEND-140\nScenario S1: Why from the recorded decision"| R140[[WEB-FRONTEND-140]]
    W2 -.->|"WEB-FRONTEND-140\nScenario S2: no decision, no section"| R140
    KD1 -.->|"WEB-FRONTEND-141\nScenario S1: sections by step kind"| R141[[WEB-FRONTEND-141]]
    KD2 -.->|"WEB-FRONTEND-141\nScenario S1: sections by step kind"| R141
    SH1 -.->|"WEB-FRONTEND-142\nScenario S1: Show in 3D selects a part"| R142[[WEB-FRONTEND-142]]
    SH2 -.->|"WEB-FRONTEND-142\nScenario S1: absent when no related part"| R142
    TR1 -.->|"WEB-FRONTEND-143\nScenario S1: shortcuts are conditional"| R143[[WEB-FRONTEND-143]]
    R3a -.->|"GAP: output / input part-id fallbacks have no scenario"| GAP7[[gap]]
    TR2 -.->|"GAP: Run Inspector button has no scenario (only Open in Trace)"| GAP7
```

## `ProjectMenu` (components/ProjectMenu.tsx)

```mermaid
flowchart TD
    A(["ProjectMenu(currentId, currentName, onList, onOpen, onNew)"]) --> B["button with name: aria-haspopup=menu, aria-expanded"]
    B --> C{"clicked"}
    C -->|"closed"| D["show: ++requests; open; onList()"]
    C -->|"open"| E["close without refocus"]
    D --> F{"onList result still the latest request?"}
    F -->|ok| G["rows = returned list, newest activity first"]
    F -->|error| H["rows = [] so only the current project and New project show"]
    F -->|"superseded"| I(["ignored"])
    G --> J{"current project in the list?"}
    H --> J
    J -->|no| K["prepend the current project"]
    J -->|yes| L["list as returned"]
    K --> M["menu: 'New project' first, then rows; current has aria-current; name, relative time, message count"]
    L --> M
    M --> N["focus the first item on open"]
    M --> O{"key or pointer"}
    O -->|"Escape"| P["stopPropagation; close; refocus the button"]
    O -->|"ArrowDown, ArrowUp, Home, End"| Q["move focus, wrapping"]
    O -->|"pointerdown outside or focus leaves"| R["close without refocus"]
    O -->|"New project"| S["close with refocus; onNew()"]
    O -->|"a project row"| T["close with refocus; onOpen(id) (the app ignores the current one)"]
    r50[["WEB-FRONTEND-050"]]
    r51[["WEB-FRONTEND-051"]]
    M -.->|"WEB-FRONTEND-050<br/>S1 Menu lists new project, then the projects"| r50
    Q -.->|"WEB-FRONTEND-050<br/>S2 Keyboard and focus"| r50
    P -.->|"WEB-FRONTEND-050<br/>S2 Escape closes, focus back on the button"| r50
    H -.->|"WEB-FRONTEND-050<br/>S3 List failure falls back to the current project"| r50
    S -.->|"WEB-FRONTEND-051<br/>S2 New project starts empty"| r51
    T -.->|"WEB-FRONTEND-051<br/>S1 Choosing a project opens its conversation"| r51
```

## components/Chat/states — callouts and `composerDisabled`

```mermaid
flowchart TD
    A(["composerDisabled(config)"]) --> B{"config loaded and has_key false?"}
    B -->|yes| C(["true"])
    B -->|no| D(["false"])
    E(["NoKeyCallout"]) --> F["explains missing ANTHROPIC_API_KEY"]
    G(["ConnectionLostCallout"]) --> H["buttons: Retry now / Stay offline"]
    I(["BudgetCallout"]) --> J["states which budget was hit"]
    C -.->|"WEB-FRONTEND-011\nScenario: composer disabled without key"| R11[[WEB-FRONTEND-011]]
    H -.->|"WEB-FRONTEND-012\nScenario: Retry now / Stay offline"| R12[[WEB-FRONTEND-012]]
    J -.->|"WEB-FRONTEND-013\nScenario: budget callout"| R13[[WEB-FRONTEND-013]]
```

## `parseVerificationReport` and `isVerificationStep` (verification/report.ts)

```mermaid
flowchart TD
    A(["parseVerificationReport(output)"]) --> B{"plain object?"}
    B -->|no| N(["null"])
    B -->|yes| C{"revision_number number, summary string, stale boolean?"}
    C -->|no| N
    C -->|yes| D{"verdict in PASS, REPAIR, INCONCLUSIVE and checks an array?"}
    D -->|no| N
    D -->|yes| E["parseCheck each: id, one of six statuses, required boolean, message, part_ids strings"]
    E --> F{"any check null?"}
    F -->|yes| N
    F -->|no| G(["typed report; extra fields such as details dropped"])
    S(["isVerificationStep(step)"]) --> T{"name verify_design and status ok?"}
    T -->|no| U(["false"])
    T -->|yes| V{"output parses as a report?"}
    V -->|yes| W(["true; step kind is irrelevant"])
    V -->|no| U
    r30[["WEB-FRONTEND-030"]]
    G -.->|"WEB-FRONTEND-030<br/>S1 A valid report parses, extra fields are ignored"| r30
    N -.->|"WEB-FRONTEND-030<br/>S2 Anything that is not a report is null"| r30
    W -.->|"WEB-FRONTEND-030<br/>S3 Only successful verify_design steps with a report count"| r30
    U -.->|"WEB-FRONTEND-030<br/>S3 error step, other name, non-report output"| r30
```

## `VerdictPill` and `CheckStatusBadge` (verification/VerdictPill.tsx)

```mermaid
flowchart TD
    A(["VerdictPill(verdict, revision)"]) --> B["VERDICT_LOOK: PASS check-circle, REPAIR octagon-cross, INCONCLUSIVE question-circle, stale clock, none dashed circle"]
    B --> C["span status--tone: aria-hidden svg + catalog label"]
    C --> D{"verdict stale and revision given?"}
    D -->|yes| E["struck-through Rev.NN in s + sr-only 'out of date' hint"]
    D -->|no| F["no revision text"]
    G(["CheckStatusBadge(status)"]) --> H["CHECK_LOOK: six distinct shapes (FAIL reuses the REPAIR octagon, NOT_EVALUATED the dashed circle), catalog label"]
    r31[["WEB-FRONTEND-031"]]
    r35[["WEB-FRONTEND-035"]]
    r61[["WEB-FRONTEND-061"]]
    B -.->|"WEB-FRONTEND-031<br/>S1 Each verdict has its own shape and label"| r31
    E -.->|"WEB-FRONTEND-031<br/>S2 The stale and not-verified variants"| r31
    C -.->|"WEB-FRONTEND-035<br/>S1 never colour-only, catalog-backed"| r35
    E -.->|"WEB-FRONTEND-035<br/>S1 hint exposes the stale state to assistive technology"| r35
    H -.->|"WEB-FRONTEND-061<br/>S1 six statuses with six shapes"| r61
    H -.->|"WEB-FRONTEND-035<br/>S1 check statuses carry a shape and a label"| r35
```

## `ChecksList` (verification/ChecksList.tsx)

```mermaid
flowchart TD
    A(["ChecksList(report)"]) --> B["facts: Rev.NN and VerdictPill(report.verdict); summary text"]
    B --> C["ordered list, one item per check in report order"]
    C --> D["check id in monospace, CheckStatusBadge, 'required' when required, message"]
    D --> E{"part_ids non-empty?"}
    E -->|yes| F["part ids line"]
    E -->|no| G["no parts line"]
    r33[["WEB-FRONTEND-033"]]
    C -.->|"WEB-FRONTEND-033<br/>S1 Checks are listed in report order"| r33
    F -.->|"WEB-FRONTEND-033<br/>S1 failing check shows its part ids"| r33
```

## `useVerification` (verification/useVerification.ts)

```mermaid
flowchart TD
    A(["useVerification(api, projectId, revisionNumber, runsFinished)"]) --> B{"projectId or revisionNumber null?"}
    B -->|yes| C(["no request; returns null"])
    B -->|no| D["effect on api, projectId, revisionNumber, runsFinished: ++latest; getVerification(projectId)"]
    D --> E{"response"}
    E -->|"still the latest request"| F["setAnswer(answer)"]
    E -->|"older request"| G["dropped"]
    E -->|"failed"| H["keep the last good answer, no alert"]
    r34[["WEB-FRONTEND-034"]]
    F -.->|"WEB-FRONTEND-034<br/>S1, S2 current and stale answers"| r34
    C -.->|"WEB-FRONTEND-034<br/>S3 No report and no revision: no request"| r34
    H -.->|"WEB-FRONTEND-034<br/>S4 failures keep the last value"| r34
    D -.->|"WEB-FRONTEND-034<br/>S4 a run ending refreshes the chip"| r34
```

## `t` and `setCatalog` (i18n/t.ts)

```mermaid
flowchart TD
    A(["t(key, params)"]) --> B{"key in overrides or en?"}
    B -->|yes| C["template"]
    B -->|no| D{"dev build and not warned yet?"}
    D -->|yes| E["console.warn once; return key"]
    D -->|no| F["return key"]
    C --> G["replace {name} placeholders with params; unknown placeholders stay"]
    H(["setCatalog(partial)"]) --> I["swap the override layer; forget warned keys"]
    r16[["WEB-FRONTEND-016"]]
    G -.->|"WEB-FRONTEND-016<br/>S1 Strings come from the catalog"| r16
    I -.->|"WEB-FRONTEND-016<br/>S1 catalog override changes the UI text"| r16
    E -.->|"WEB-FRONTEND-016<br/>S2 Missing key fallback"| r16
```

## Known gaps

- `parseFrame`: malformed-JSON frame is dropped silently; no scenario (`shortcut:` comment in code).
- `subscribeRun`: non-OK response / missing body throws, and CRLF normalisation — neither has a scenario.
- `Composer`: a `draft` with the same text as the current input, a draft arriving while a message is being sent, and the `stopping` reset when the run ends have no scenario of their own; `SelectionCard` / the `onAsk`-absent branch has none.
- `useProject.send` returns `false` when data is not loaded yet; `describe()` falls back to `error.generic`; `cancel` error path — none has a scenario.
- `useVerification`: a response superseded by a newer request is dropped; it has a test without a scenario ID (`useVerification.test.tsx`), WEB-FRONTEND-034 names only S1–S4.
- `App`: the REPAIR-then-PASS sequence across step lines and the chip is covered by an App test without a scenario ID; it combines 032.S2 and 034.S4. `App` wiring of the step drawer (`decisions`, `partIds`, `onShowIn3D`) is covered only by direct `StepDrawer` tests, not by an App-level scenario.
- `TopBar`: `.topbar__verification` renders an empty `role="status"` region while the first answer is loading; no scenario pins this.
- `loadRevisionModel`: the network-failure and parse-failure branches (fall back to boxes) have no scenario; only the 503 branch does (111.S1). `useRevisionModel` dropping a superseded load result has none.
- `Viewport`: the Orbit / Pan "click does not select" rule, `H` hide and show-all, the `I` / `L` / `V` / `1–6` key wiring, Tab past the ends leaving the viewport, Esc cancelling a pending measure pick, and the Viewport-to-camera-rig wiring of double-click focus (`rig.focus`) have no scenario or test; 120.S4, 124.S2 and 125.S1 cover only the pure helpers and the scene-level callbacks. The measure readout wiring (two clicks, Tab pair) is unexercised at component level.
- `RunOutcome`: a still-running run (nothing shown) and a stale PASS report ("Not fully verified") have no scenario; 134.S1 covers PASS, REPAIR and no report. `phaseSummary` without a recorded decision (falls back to the last step's result) has none.
- `StepDrawer`: the `output.part_ids` / `output.part_id` / `input.part_id` fallbacks of "Show in 3D" and the Run Inspector button are not covered by a scenario.
- `VerdictPill`: `check.status.*` and `verdict.*` keys are catalog-backed (035.S1) but nothing checks contrast of the tone classes beyond token existence (031.S3).
- Browser rendering never verified: focus, 44 px targets, the WebGL cross-fade, GLB loading against a live backend, camera moves from the rig, the view-cube button layout and the keyboard overlay were only exercised in jsdom / test-renderer (`Canvas` is mocked), never in a real browser.
- `renderRunStatus` / `BudgetCallout` "Continue" action (new run restating the original request, with selected-part context) and the no-revision body: WEB-FRONTEND-013 only specifies "Stop here".
- `App` / `Viewport` is given `parts.filter(...)`, a new array on every `App` render. `useRevisionTransition` compares by reference, so any `App` re-render (for example selecting a part) restarts the 300 ms cross-fade when reduced motion is off. No scenario pins this; not checked in a browser.
- `App` / a hidden part that is also selected: the selection card disappears (it looks the part up in the visible parts) while the composer chip stays. No scenario.
- `App` / `revisionError` is derived by comparing `p.alert` with the catalog text of `error.revision`; the lock failure banner over the viewport (selection-card path, `parts.lockError`) has no scenario (071.S2 covers only the handler calls); `toggleLock` does nothing when no project is loaded.
- `App` / `LockSuggestion` `onLock` locks parts one by one; a failure part-way leaves the first parts locked and the suggestion still listing them. Clearing the suggestion at the next send and at a project change has no scenario (072 mentions the project change only in text).
- `suggestLocks` / the check uses the parts of the revision at send time; the chip-prefixed `@id` of the selected part also counts as a mention. No scenario for the chip case.
- `PartsLayer` / Escape closing the panel without clearing the selection is in the 070 requirement text but has no scenario. `RevisionPopover` and `PartsLayer` both listen to `Escape` in the capture phase on `document`; `stopPropagation` does not stop the other listener, so one Escape closes both when both are open.
- `PartsPanel` / moving focus with Tab into a row does not select it (only arrows and click do).
- `RevisionPopover` / the check list uses `verification.report` even when `stale`, with no stale marking; the revision list is loaded once when the popover opens and is not refreshed when a new revision arrives; a failed Compare has no retry control; `TopBar` never clears the restore announcement text.
- `RevisionButton` / while `verification` is `null` (loading, or the first request failed) only "Rev.NN" is shown; `useVerification` does not reset its answer on a project switch, so the previous project's verdict can show until the new request returns; `checkCounts` yields "0 of 0 checks" for a report without required checks. None has a scenario.
- `AskCard` / the "Answer sent." state (card stays disabled until the step finishes), a missing or non-string `question` (no card) and non-string `options` (filtered out) have no scenario; the polite "The agent has a question" announcement is not tested.
- `Viewport` / Escape clearing the selection is in the 010 requirement text with no scenario, and it also fires while the step drawer is open (the drawer's own Escape handler closes it at the same time).
