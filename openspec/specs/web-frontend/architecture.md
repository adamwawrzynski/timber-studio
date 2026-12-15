# web-frontend — Code Paths

Diagram of `web/src/` (App.tsx, components/, revisions/, parts/, ask/, viewport/, verification/, state/, api/, i18n/), annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class. Regenerated on each run; put manual notes in the spec's requirement text.

Not diagrammed (no branch beyond rendering props or a constant lookup): `UserMessage`, `StatusBadge` / `StatusIcon` (icon + label lookup by status), `sceneTheme`, `main.tsx`, CSS and token files, and the one-line wrappers of `api/client.ts` (`getConfig`, `listProjects`, `createProject`, `getProject`, `getMessages`, `listRuns`, `getRevision`, `startRun`, `getRun`, `cancelRun` go through `request`; `getVerification` is WEB-FRONTEND-034; `listRevisions`, `restoreRevision`, `getRevisionDiff`, `getRevisionVerification` are WEB-FRONTEND-065 and hit exactly the paths of 065.S1; `lockPart` is WEB-FRONTEND-070; `answerQuestion` is WEB-FRONTEND-080). WEB-FRONTEND-019 (coverage scanner) lives in `scripts/check_requirement_coverage.py`, outside `web/src`. Calls into other separately diagrammed functions are drawn as plain text edges.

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

## `reduce` / `apply` (state/runReducer.ts)

```mermaid
flowchart TD
    A(["reduce(state, event)"]) --> B{"event.seq <= lastSeq?"}
    B -->|yes| C(["state unchanged: duplicate"])
    B -->|no| D{"event.seq > lastSeq + 1?"}
    D -->|yes| E(["needsResync = true, event not applied"])
    D -->|no| F{"apply: event.type"}
    F -->|"run.started"| G["provider, model, startedAt"]
    F -->|"step.started"| H["append step status running"]
    F -->|"step.finished"| I["patch step: status, output, error, duration"]
    F -->|"assistant.delta"| J["append text to message id, final false"]
    F -->|"assistant.message"| K["replace text, final true"]
    F -->|"revision.created"| L["append to revisions"]
    F -->|"run.finished"| M["status, usage, error, finishedAt"]
    F -->|"unknown"| N["return state unchanged"]
    G --> O(["lastSeq = seq; event kept in events"])
    H --> O
    I --> O
    J --> O
    K --> O
    L --> O
    M --> O
    N --> P(["lastSeq = seq; event not kept"])
    r5[["WEB-FRONTEND-005"]]
    r8[["WEB-FRONTEND-008"]]
    C -.->|"WEB-FRONTEND-005<br/>S3 duplicates ignored"| r5
    E -.->|"WEB-FRONTEND-005<br/>S3 gap sets needsResync"| r5
    I -.->|"WEB-FRONTEND-005<br/>S1 Step lifecycle"| r5
    K -.->|"WEB-FRONTEND-005<br/>S2 Assistant text assembly"| r5
    M -.->|"WEB-FRONTEND-005<br/>S4 Run completion"| r5
    P -.->|"WEB-FRONTEND-005<br/>S3 unknown types ignored"| r5
    K -.->|"WEB-FRONTEND-008<br/>S1 Streaming answer"| r8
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
    C -->|yes| D["reset selection, draft, open step, dismissed budgets, hidden ids, lock suggestion, lock error"]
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
    H --> R["NoKeyCallout under the transcript"]
    F --> S["Viewport(parts without hidden ids, onAsk, onToggleLock)"]
    S --> T{"onAsk"}
    T --> U["setDraft(Tell me about this part.): replaces text, focuses, sends nothing"]
    S --> V{"onToggleLock from the selection card"}
    V --> W["lockPart then adoptRevision"]
    W --> X{"failed?"}
    X -->|yes| Y["role=alert 'Could not change the lock' over the viewport"]
    F --> Z["PartsLayer(parts incl. hidden, hidden ids, verification, toggles)"]
    Z --> Z1["toggleHidden: viewport only, revision unchanged"]
    Z --> Z2["toggleLock: lockPart then adoptRevision; rejects to the panel"]
    O --> LS["LockSuggestion onLock: toggleLock(id, true) per id, then clear"]
    F --> AA{"StepDrawer open?"}
    AA -->|yes| AB["StepDrawer(step, run events, trigger)"]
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
    A --> D["AskCard(run, actionsApi)"]
    A --> E{"run.status budget_exceeded and not dismissed?"}
    E -->|no| F(["no budget callout"])
    E -->|yes| G["BudgetCallout(iterations, latest revision number)"]
    G --> H{"user action"}
    H -->|"Stop here"| I(["dismiss this run's callout"])
    H -->|"Continue"| J["dismiss; send 'continue' prompt restating the run's original request, with selected part context"]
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
    A(["PartsLayer(parts, selectedId, hiddenIds, verification, handlers)"]) --> B["Parts button aria-expanded, aria-controls"]
    B --> C{"clicked"}
    C --> D["toggle open"]
    D --> E{"open?"}
    E -->|no| F(["only the button"])
    E -->|yes| G["PartsPanel with onClose = close"]
    G --> H{"Escape (document, capture)"}
    H --> I["stopPropagation so the selection is not cleared; close; focus the Parts button"]
    r70[["WEB-FRONTEND-070"]]
    B -.->|"WEB-FRONTEND-070<br/>toggle button, not a permanent panel"| r70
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
    E -->|yes| F(["question; options = string entries of input.options"])
    r80[["WEB-FRONTEND-080"]]
    C -.->|"WEB-FRONTEND-080<br/>S3 Only a running question shows a card"| r80
    F -.->|"WEB-FRONTEND-080<br/>S1 question and options"| r80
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
    E --> I{"answer chosen"}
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

## `useRevisionTransition` (viewport/useRevisionTransition.ts)

```mermaid
flowchart TD
    A(["useRevisionTransition(parts, reducedMotion)"]) --> B{"parts !== state.to (reference)?"}
    B -->|no| C(["keep state"])
    B -->|yes| D{"reducedMotion?"}
    D -->|yes| E["to = parts, from = null, progress 1: swap at once"]
    D -->|no| F["to = parts, from = previous to, progress 0"]
    F --> G["tick(deltaMs) from useFrame: progress += delta / 300ms"]
    G --> H{"progress >= 1?"}
    H -->|no| G
    H -->|yes| I(["from = null"])
    r9[["WEB-FRONTEND-009"]]
    r15[["WEB-FRONTEND-015"]]
    F -.->|"WEB-FRONTEND-009<br/>S3 previous revision stays displayed while the new one fades in"| r9
    E -.->|"WEB-FRONTEND-015<br/>S3 swaps revisions without a transition"| r15
```

## `ViewportControls`, `Ticker` and `Viewport` (viewport/Viewport.tsx)

```mermaid
flowchart TD
    A(["Viewport(parts, selectedId, onSelect, onClear, revisionError, onAsk, onToggleLock)"]) --> B["useReducedMotion(); useRevisionTransition(parts)"]
    B --> C["Canvas role=img: PartsScene(to, opacity = progress)"]
    C --> D{"transition from != null?"}
    D -->|yes| E["PartsScene(from, non-interactive, opacity 1 - progress); Ticker drives tick"]
    D -->|no| F["no outgoing scene"]
    C --> G["ViewportControls: OrbitControls damping off and no auto-rotate when reduced motion"]
    A --> H{"selectedId set?"}
    H -->|yes| I["document keydown: Escape calls onClear (bubble phase)"]
    A --> J{"selected part present in displayed parts?"}
    J -->|yes| K["SelectionCard in a polite live region; lock handler bound to that part"]
    J -->|no| L["no card"]
    A --> M{"displayed parts empty?"}
    M -->|yes| N["empty-state text"]
    A --> O{"revisionError?"}
    O -->|yes| P["role=alert 'revision failed to load'"]
    r9[["WEB-FRONTEND-009"]]
    r10[["WEB-FRONTEND-010"]]
    r15[["WEB-FRONTEND-015"]]
    N -.->|"WEB-FRONTEND-009<br/>S2 Scene content and empty state"| r9
    E -.->|"WEB-FRONTEND-009<br/>S3 Revision swap keeps the scene populated"| r9
    P -.->|"WEB-FRONTEND-009<br/>S3 a failed request keeps the previous revision and shows an alert"| r9
    G -.->|"WEB-FRONTEND-015<br/>S3 damping and auto-rotate disabled"| r15
    K -.->|"WEB-FRONTEND-010<br/>S1 Click selects, click away clears"| r10
    I -.->|"WEB-FRONTEND-010<br/>Escape clears the selection: requirement text only"| r10
```

## `PartsScene` (viewport/PartsScene.tsx)

```mermaid
flowchart TD
    A(["PartsScene(parts, selectedId, onSelect, onClear, opacity, interactive)"]) --> B["group onPointerMissed = onClear when interactive"]
    B --> C["for each part: partToMesh(part)"]
    C --> D{"mesh.kind"}
    D -->|cylinder| E["cylinderGeometry radius size x/2, height size y"]
    D -->|tapered_leg| F["4-segment cylinder turned 45 degrees, scaled by size, bottom radius times taper"]
    D -->|"box or other"| G["boxGeometry(size)"]
    C --> H{"interactive?"}
    H -->|yes| I["onClick: stopPropagation; onSelect(part.id)"]
    H -->|no| J["no handlers: outgoing scene"]
    C --> K{"mesh.locked?"}
    K -->|yes| L["dashed Edges in the lock colour + Lock icon marker"]
    K -->|no| M["no lock styling"]
    C --> N{"part.id is selectedId?"}
    N -->|yes| O["solid selection Edges (also on a locked part)"]
    r9[["WEB-FRONTEND-009"]]
    r10[["WEB-FRONTEND-010"]]
    r71[["WEB-FRONTEND-071"]]
    E -.->|"WEB-FRONTEND-009<br/>S4 Kinds map to shapes"| r9
    F -.->|"WEB-FRONTEND-009<br/>S4 Kinds map to shapes"| r9
    G -.->|"WEB-FRONTEND-009<br/>S2 Scene content: one mesh per part"| r9
    I -.->|"WEB-FRONTEND-010<br/>S1 Click selects"| r10
    B -.->|"WEB-FRONTEND-010<br/>S1 click away clears"| r10
    O -.->|"WEB-FRONTEND-010<br/>outline with the selection style"| r10
    L -.->|"WEB-FRONTEND-071<br/>dashed outline and padlock marker: visual only, no scenario"| r71
```

## `SelectionCard` (viewport/SelectionCard.tsx)

```mermaid
flowchart TD
    A(["SelectionCard(part, onClear, onAsk, onToggleLock)"]) --> B["name, id in monospace, material, size x y z mm"]
    A --> C["close button: onClear"]
    A --> D{"part.locked?"}
    D -->|yes| E["'Locked' label with Lock svg"]
    D -->|no| F["no label"]
    A --> G{"onToggleLock given?"}
    G -->|yes| H["Lock or Unlock button: onToggleLock(not locked)"]
    G -->|no| I["no lock button"]
    A --> J{"onAsk given?"}
    J -->|yes| K["'Ask about this' button: onAsk"]
    J -->|no| L["no ask button"]
    r10[["WEB-FRONTEND-010"]]
    r20[["WEB-FRONTEND-020"]]
    r71[["WEB-FRONTEND-071"]]
    B -.->|"WEB-FRONTEND-010<br/>S1 card shows name, id, material and size"| r10
    E -.->|"WEB-FRONTEND-071<br/>S2 Locked text with an svg"| r71
    H -.->|"WEB-FRONTEND-071<br/>S2 Lock and Unlock call the handler with the opposite state"| r71
    K -.->|"WEB-FRONTEND-020<br/>S1 Ask about this prefills the composer"| r20
```

## `Chat` and `RunEntry` (components/Chat/Chat.tsx)

```mermaid
flowchart TD
    A(["Chat(transcript, useRunFeed, composer, onPickExample, renderRunStatus, children)"]) --> B["region 'Design chat': header, transcript list"]
    B --> C{"item kind"}
    C -->|user| D["UserMessage"]
    C -->|run| E["RunEntry: useRunFeed(runId, initialEvents, follow)"]
    E --> F["effect: onReportRun(feed.run) on every change"]
    E --> G["RunCard(run, number)"]
    E --> H["renderRunStatus(feed): banner, callouts, ask card"]
    B --> I{"onPickExample given and transcript empty?"}
    I -->|yes| J["Welcome"]
    I -->|no| K["no welcome"]
    B --> L["children (no-key callout, lock suggestion), then Composer"]
    r1[["WEB-FRONTEND-001"]]
    r8[["WEB-FRONTEND-008"]]
    r40[["WEB-FRONTEND-040"]]
    B -.->|"WEB-FRONTEND-001<br/>S1 region named Design chat"| r1
    D -.->|"WEB-FRONTEND-008<br/>S3 user message directly before its card"| r8
    G -.->|"WEB-FRONTEND-008<br/>S4 A run without assistant text is still shown"| r8
    J -.->|"WEB-FRONTEND-040<br/>S1 Empty chat shows the welcome"| r40
    K -.->|"WEB-FRONTEND-040<br/>S2 Welcome disappears with the first message"| r40
```

## `RunCard` and `PhaseSection` (components/Chat/RunCard.tsx)

```mermaid
flowchart TD
    A(["RunCard(run, number, onOpenStep)"]) --> B["open = manual toggle, else running or failed"]
    B --> C["header: toggle button 'Run #N', StatusBadge, duration"]
    A --> D["phases = groupPhases(run.steps)"]
    D --> E["body hidden unless open: one PhaseSection per phase"]
    E --> F{"phase.status is not ok? (running or error)"}
    F -->|yes| G["phase starts expanded"]
    F -->|no| H["phase starts collapsed"]
    G --> I["StepLine per step"]
    H --> I
    A --> J{"status failed and run.error?"}
    J -->|yes| K["role=alert with the error"]
    A --> L["AssistantMessage(run) below the card"]
    r6[["WEB-FRONTEND-006"]]
    r8[["WEB-FRONTEND-008"]]
    r14[["WEB-FRONTEND-014"]]
    C -.->|"WEB-FRONTEND-006<br/>S1 Card header: Run #N, status, duration"| r6
    I -.->|"WEB-FRONTEND-006<br/>S1 step lines in event order"| r6
    K -.->|"WEB-FRONTEND-014<br/>S2 Failed run shows its error in an alert"| r14
    C -.->|"WEB-FRONTEND-014<br/>S1 cancelled label"| r14
    L -.->|"WEB-FRONTEND-008<br/>S1 Streaming answer inside the run's card"| r8
```

## `groupPhases` and helpers (components/Chat/format.ts)

```mermaid
flowchart TD
    A(["groupPhases(steps)"]) --> B["phase of a step = step.phase, else verify for kind check, else design"]
    B --> C{"same phase as the previous step?"}
    C -->|yes| D["append to that phase"]
    C -->|no| E["start a new phase"]
    D --> F["phase status: error if any error, else running if any running, else ok"]
    E --> F
    G(["summarize(output)"]) --> H{"output null?"}
    H -->|yes| I(["empty string"])
    H -->|no| J{"output.summary is a string?"}
    J -->|yes| K(["the summary"])
    J -->|no| L(["JSON cut to 60 characters"])
    M(["relativeTime(iso)"]) --> N{"parsable?"}
    N -->|no| O(["empty string"])
    N -->|yes| P(["'3 hours ago' style via Intl.RelativeTimeFormat"])
    r6[["WEB-FRONTEND-006"]]
    r50[["WEB-FRONTEND-050"]]
    K -.->|"WEB-FRONTEND-006<br/>S1 short result"| r6
    P -.->|"WEB-FRONTEND-050<br/>S1 last activity as relative time"| r50
```

## `StepLine` (components/Chat/StepLine.tsx)

```mermaid
flowchart TD
    A(["StepLine(step, onOpen)"]) --> B["report = parseVerificationReport(output) when isVerificationStep(step)"]
    B --> C["line button: kind icon (spinner when running), name in monospace, summarize(output), duration"]
    C --> D{"report?"}
    D -->|yes| E["VerdictPill(report.verdict) between summary and duration; never stale"]
    D -->|no| F["no pill: running, errored or ordinary step"]
    C --> G{"step.status running?"}
    G -->|yes| H["aria-live polite; spinner with sr-only 'running'"]
    G -->|no| I["sr-only 'kind, status' text"]
    C --> J{"step.status error and error text?"}
    J -->|yes| K["role=alert with the error, always shown"]
    C --> L["click opens the step drawer with this line as trigger"]
    r6[["WEB-FRONTEND-006"]]
    r7[["WEB-FRONTEND-007"]]
    r32[["WEB-FRONTEND-032"]]
    K -.->|"WEB-FRONTEND-006<br/>S2 Errors stay expanded and announced"| r6
    H -.->|"WEB-FRONTEND-006<br/>S2 running step announced politely"| r6
    I -.->|"WEB-FRONTEND-006<br/>S1 status text: sr-only only, not visible"| r6
    L -.->|"WEB-FRONTEND-007<br/>S1 activating a line opens the drawer"| r7
    E -.->|"WEB-FRONTEND-032<br/>S1, S2 pill next to the summary"| r32
    F -.->|"WEB-FRONTEND-032<br/>S3 Running, errored and ordinary steps have no pill"| r32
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

## `Composer` (components/Chat/Composer.tsx)

```mermaid
flowchart TD
    A(["Composer(onSend, onStop, sending, running, alert, chip, draft, placeholder)"]) --> B{"draft is a new object?"}
    B -->|yes| C["text = draft.text; focus the input; nothing sent"]
    B -->|no| D["keep text"]
    C --> E["canSend = text.trim() non-empty and not busy and not running"]
    D --> E
    E --> F{"submit: Enter without Shift, or form submit"}
    F --> G{"canSend and no submit in flight?"}
    G -->|no| H(["ignored"])
    G -->|yes| I["pending; onSend(text.trim())"]
    I --> J{"returned true?"}
    J -->|yes| K(["clear the text"])
    J -->|no| L(["keep the text"])
    F -->|"Shift+Enter"| M["newline"]
    A --> N{"running?"}
    N -->|yes| O["send button reads 'Working...', Stop button: onStop"]
    A --> P{"alert and chip"}
    P --> Q["role=alert message; removable chip '@id name'"]
    A --> R["textarea readOnly while busy; placeholder from the app, else default"]
    r3[["WEB-FRONTEND-003"]]
    r10[["WEB-FRONTEND-010"]]
    r14[["WEB-FRONTEND-014"]]
    r20[["WEB-FRONTEND-020"]]
    r41[["WEB-FRONTEND-041"]]
    r42[["WEB-FRONTEND-042"]]
    K -.->|"WEB-FRONTEND-003<br/>S1 Submit clears the composer"| r3
    L -.->|"WEB-FRONTEND-003<br/>S4, S6 typed text stays on failure"| r3
    H -.->|"WEB-FRONTEND-003<br/>S2 Empty input is not sent; S5 disabled while the POST is in flight"| r3
    M -.->|"WEB-FRONTEND-003<br/>S1 Shift+Enter inserts a newline"| r3
    O -.->|"WEB-FRONTEND-003<br/>S3 Active run locks the composer"| r3
    O -.->|"WEB-FRONTEND-014<br/>S1 Stop cancels the run"| r14
    C -.->|"WEB-FRONTEND-020<br/>S1 Ask about this prefills the composer"| r20
    C -.->|"WEB-FRONTEND-041<br/>S1 Example fills the composer without sending"| r41
    Q -.->|"WEB-FRONTEND-010<br/>S2 chip '@P-001 Shelf'"| r10
    R -.->|"WEB-FRONTEND-042<br/>S1 Placeholder changes after the first message"| r42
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

## `StepDrawer` (components/StepDrawer.tsx)

```mermaid
flowchart TD
    A(["StepDrawer(step, events, trigger, onClose)"]) --> B["report = parseVerificationReport(output) when isVerificationStep(step)"]
    B --> C["focus the panel; on unmount focus the trigger"]
    C --> D{"Escape (document, bubble) or close button"}
    D -->|yes| E["onClose; focus returns to the step line"]
    C --> F{"tab"}
    F -->|"raw"| G["events whose payload.step_id equals the step, as JSON"]
    F -->|"details"| H["status badge and duration"]
    H --> I{"report?"}
    I -->|yes| J["ChecksList(report)"]
    I -->|no| K["no check list"]
    J --> L["Input and Output JSON"]
    K --> L
    L --> M{"step.error?"}
    M -->|yes| N["Error block"]
    r7[["WEB-FRONTEND-007"]]
    r33[["WEB-FRONTEND-033"]]
    L -.->|"WEB-FRONTEND-007<br/>S1 Drawer shows step details"| r7
    G -.->|"WEB-FRONTEND-007<br/>S1 Raw tab with the step's events"| r7
    E -.->|"WEB-FRONTEND-007<br/>S2 Drawer closes and restores focus"| r7
    J -.->|"WEB-FRONTEND-033<br/>S1 Checks are listed in report order"| r33
    K -.->|"WEB-FRONTEND-033<br/>S2 Other steps keep the old drawer"| r33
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

## `composerDisabled` and the state callouts (components/Chat/states/)

```mermaid
flowchart TD
    A(["composerDisabled(config)"]) --> B{"config loaded and has_key false?"}
    B -->|yes| C(["true"])
    B -->|no| D(["false: includes config not loaded yet"])
    E(["NoKeyCallout(config)"]) --> F{"has_key false?"}
    F -->|yes| G["in-chat callout 'Live design needs a model key.' with hint, role=status"]
    F -->|no| H(["null"])
    I(["ReconnectingBanner(streamStatus)"]) --> J{"state reconnecting?"}
    J -->|yes| K["polite banner 'Reconnecting...' with 'Attempt n of MAX_ATTEMPTS'"]
    J -->|no| L(["null"])
    M(["ConnectionLostCallout(streamStatus)"]) --> N{"state lost?"}
    N -->|yes| O["'Connection lost.' with Retry now and Stay offline"]
    N -->|no| P(["null"])
    Q(["BudgetCallout(iterations, revisionNumber)"]) --> R{"revisionNumber null?"}
    R -->|yes| S["body without a revision"]
    R -->|no| T["body with iterations and 'Rev.NN is saved'"]
    S --> U["actions: Continue, Stop here"]
    T --> U
    r11[["WEB-FRONTEND-011"]]
    r12[["WEB-FRONTEND-012"]]
    r13[["WEB-FRONTEND-013"]]
    C -.->|"WEB-FRONTEND-011<br/>S1 composer send disabled without a key"| r11
    D -.->|"WEB-FRONTEND-011<br/>S2 Key present: composer enabled"| r11
    G -.->|"WEB-FRONTEND-011<br/>S1 callout inside the chat"| r11
    H -.->|"WEB-FRONTEND-011<br/>S2 no key callout when a key is present"| r11
    K -.->|"WEB-FRONTEND-012<br/>S1 Automatic reconnection"| r12
    O -.->|"WEB-FRONTEND-012<br/>S2 Manual retry after exhaustion"| r12
    T -.->|"WEB-FRONTEND-013<br/>S1 Budget callout mentions iterations and Rev.07"| r13
    S -.->|"WEB-FRONTEND-013<br/>no revision variant: no scenario"| r13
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

- `RunCard` / `StepLine` (`revision.created` event, "Rev.NN saved" line): WEB-FRONTEND-006.S3 requires it, but no component renders it. The reducer keeps `revisions` and only `App`'s budget callout and `useProject.reportRun` read them.
- `RunCard` / `PhaseSection` / `groupPhases` (a card collapses when the run is not running or failed, and steps are grouped into design / verify phases that start collapsed when `ok`): no requirement or scenario describes this. WEB-FRONTEND-006.S1 assumes step lines are visible in a finished run.
- `StepLine` / the status text "ok" and "running" is `sr-only` (icon only on screen); 006.S1/S2 ask for a text label next to the shape icon.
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
- `parseFrame` / a malformed JSON frame is dropped silently (the seq-gap check then triggers a resync); `subscribeRun` / a non-OK response or missing body throws, and CRLF normalisation: no scenarios.
- `useProject` / `send` returns `false` when the project data is not loaded; `describe()` falls back to `error.generic`; `cancel` error path; a `bootstrap` failure with an `openId`: none has a scenario.
- `Viewport` / Escape clearing the selection is in the 010 requirement text with no scenario, and it also fires while the step drawer is open (the drawer's own Escape handler closes it at the same time).
- `Composer` / a no-key state sets `sending`, so the textarea is `readOnly` (an example still fills it); a draft with the same text as the current input and a draft arriving while a message is being sent have no scenario.
- Browser rendering, focus rings, 44 px targets, the WebGL cross-fade, the dashed lock outline and padlock marker, and the layout of the revision button were not checked visually; this file is generated from reading the code only.
