# web-frontend — Code Paths

Generated from the code in `web/src/`, annotated with requirement/scenario IDs from `spec.md`. Regenerated on each run; put manual notes in the spec's requirement text.

Not diagrammed (purely presentational, no branches beyond rendering props): `UserMessage`, `ReconnectingBanner` (a single `attempt`/`MAX_ATTEMPTS` label, `MAX_ATTEMPTS` imported from `state/useRunStream.ts`), `TopBar` tab rendering (its verification chip is diagrammed below), `ViewportControls`, `sceneTheme`, CSS/token files. WEB-FRONTEND-019 (coverage scanner) lives in `scripts/check_requirement_coverage.py`, outside `web/src`.

## api/sse.ts — `parseFrame`

```mermaid
flowchart TD
    A(["parseFrame(raw frame text)"]) --> B["split lines; collect id / event / data fields"]
    B --> C{"data present?"}
    C -->|"no (comment / keep-alive)"| D(["ignore frame"])
    C -->|yes| E["JSON.parse(data)"]
    E --> F{"valid JSON?"}
    F -->|no| G(["drop frame silently"])
    F -->|yes| H(["emit AgentEvent with seq from id"])
    H -.->|"WEB-FRONTEND-004\nScenario: frames parsed into events"| R4[[WEB-FRONTEND-004]]
    G -.->|"GAP: no scenario"| GAP1[[gap]]
```

## api/sse.ts — `subscribeRun`

```mermaid
flowchart TD
    A(["subscribeRun(runId, after, signal)"]) --> B["fetch /events?after=N\nLast-Event-ID = last seq"]
    B --> C{"response ok and has body?"}
    C -->|no| D(["throw Error"])
    C -->|yes| E["read chunks, normalise CRLF, split on blank line"]
    E --> F["parseFrame each frame"]
    F --> G["yield event"]
    G --> H{"stream ended or aborted?"}
    H -->|"aborted"| I(["return quietly"])
    H -->|"server closed"| J(["return; caller decides to resume"])
    H -->|"more data"| E
    G -.->|"WEB-FRONTEND-004\nScenario: resume from last seq"| R4[[WEB-FRONTEND-004]]
    I -.->|"WEB-FRONTEND-004\nScenario: close stops the stream"| R4
    D -.->|"GAP: no scenario"| GAP2[[gap]]
```

## api/client.ts — `request` and `detailMessage`

```mermaid
flowchart TD
    A(["request(path, init)"]) --> B["fetch"]
    B --> C{"network failure?"}
    C -->|yes| D(["throw ApiError status 0"])
    C -->|no| E{"response.ok?"}
    E -->|yes| F(["return parsed JSON"])
    E -->|no| G["read body, detailMessage(detail)"]
    G --> H{"detail is a string?"}
    H -->|yes| I["message = detail"]
    H -->|"422 list"| J["message = detail msgs joined by '; '"]
    H -->|no| K["message = statusText"]
    I --> L(["throw ApiError status, message"])
    J --> L
    K --> L
    D -.->|"WEB-FRONTEND-018\nScenario: network failure -> status 0"| R18[[WEB-FRONTEND-018]]
    L -.->|"WEB-FRONTEND-018\nScenario: 404 / 422 detail joined"| R18
```

## state/runReducer.ts — `reduce` / `apply`

```mermaid
flowchart TD
    A(["reduce(state, event)"]) --> B{"event.seq <= state.lastSeq?"}
    B -->|yes| C(["return state unchanged (dedupe)"])
    B -->|no| D{"event.type"}
    D -->|"run.started"| E["status running, record run id"]
    D -->|"assistant.delta"| F["append to streaming text"]
    D -->|"assistant.message"| G["finalise text as message"]
    D -->|"step.started"| H["add step running"]
    D -->|"step.finished"| I["close step: status, output, error, duration"]
    D -->|"revision.created"| J["add revision, set latest number"]
    D -->|"run.finished"| K["status completed / failed / cancelled / budget"]
    D -->|"unknown"| L["ignore, keep seq"]
    E --> M(["state with lastSeq = event.seq"])
    F --> M
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    C -.->|"WEB-FRONTEND-005\nScenario: replayed event ignored"| R5[[WEB-FRONTEND-005]]
    M -.->|"WEB-FRONTEND-005\nScenario: event folded into run state"| R5
    G -.->|"WEB-FRONTEND-008\nScenario: streamed answer then final message"| R8[[WEB-FRONTEND-008]]
    K -.->|"WEB-FRONTEND-006\nScenario: terminal status"| R6[[WEB-FRONTEND-006]]
```

## state/useRunStream.ts — effect loop

```mermaid
flowchart TD
    A(["useRunStream(runId, deps)"]) --> B["fold initial events; status connecting"]
    B --> C["subscribeRun(after = lastSeq)"]
    C --> D{"event received"}
    D -->|"seq gap > 1"| E["resync: refetch events from lastSeq, reset attempt"]
    D -->|"next seq"| F["dispatch reduce"]
    F --> G{"run.finished?"}
    G -->|yes| H(["close; status per outcome"])
    G -->|no| D
    C --> I{"stream dropped?"}
    I -->|yes| J["attempt += 1"]
    J --> K{"attempt > MAX_ATTEMPTS (5)?"}
    K -->|no| L["status reconnecting, back-off, resume"]
    L --> C
    K -->|yes| M(["status lost; wait for Retry now / Stay offline"])
    M -->|"Retry now"| C
    M -->|"Stay offline"| N(["status offline"])
    E -.->|"WEB-FRONTEND-004\nScenario: gap triggers resync"| R4[[WEB-FRONTEND-004]]
    L -.->|"WEB-FRONTEND-012\nScenario: banner shows attempt n of 5"| R12[[WEB-FRONTEND-012]]
    M -.->|"WEB-FRONTEND-012\nScenario: lost -> Retry now / Stay offline"| R12
    H -.->|"WEB-FRONTEND-005\nScenario: stream follows run to finish"| R5[[WEB-FRONTEND-005]]
```

## state/useProject.ts — bootstrap, `load`, `send`, `cancel`

```mermaid
flowchart TD
    A(["bootstrap effect"]) --> B["read PROJECT_KEY from storage"]
    B --> C{"stored id?"}
    C -->|yes| D["load(id): project, transcript, revision, runs"]
    C -->|no| E["createProject, store id"]
    E --> D
    D --> F{"load failed?"}
    F -->|404 stored id| E
    F -->|other error| G(["alert = describe(err)"])
    F -->|ok| H["toTranscript(messages)"]
    H --> I{"active run in runs list?"}
    I -->|yes| J(["set runId; stream resumes with ?after"])
    I -->|no| K(["idle, ready"])

    S(["send(text)"]) --> T{"data loaded?"}
    T -->|no| U(["return false"])
    T -->|yes| V["POST message"]
    V --> W{"result"}
    W -->|ok| X["runId = new run; reportRun"]
    W -->|"409 run in flight"| Y(["alert: run in progress, keep draft"])
    W -->|other| Z(["alert = describe(err), keep draft"])

    FR(["finishedRuns"]) --> FS["count of statuses that are not 'running'"]
    FS --> FT(["App passes it to useVerification: a run ending refetches the chip"])

    CA(["cancel()"]) --> CB["POST cancel"]
    CB --> CC{"error?"}
    CC -->|yes| CD(["alert = describe(err)"])
    CC -->|no| CE(["stream reports cancelled"])

    B -.->|"WEB-FRONTEND-002\nScenario: reuse stored project"| R2[[WEB-FRONTEND-002]]
    E -.->|"WEB-FRONTEND-002\nScenario: create project when none"| R2
    G -.->|"WEB-FRONTEND-002\nScenario: bootstrap failure shows alert"| R2
    J -.->|"WEB-FRONTEND-008\nScenario: reload during run resumes ?after"| R8[[WEB-FRONTEND-008]]
    H -.->|"WEB-FRONTEND-008\nScenario: no duplicate assistant text"| R8
    X -.->|"WEB-FRONTEND-003\nScenario: send locks composer"| R3[[WEB-FRONTEND-003]]
    Y -.->|"WEB-FRONTEND-003\nScenario: 409 handled"| R3
    Z -.->|"WEB-FRONTEND-003\nScenario: other failure keeps draft"| R3
    CC -.->|"WEB-FRONTEND-014\nScenario: cancel / failed alert"| R14[[WEB-FRONTEND-014]]
    FT -.->|"WEB-FRONTEND-034\nScenario S4 a run ending refreshes the chip"| R34[[WEB-FRONTEND-034]]
    U -.->|"GAP: no scenario"| GAP3[[gap]]
    CD -.->|"GAP: cancel error path has no scenario"| GAP3
```

## state/useReducedMotion.ts

```mermaid
flowchart TD
    A(["useReducedMotion()"]) --> B["subscribe to prefers-reduced-motion media query"]
    B --> C{"matches?"}
    C -->|yes| D(["true"])
    C -->|no| E(["false"])
    D -.->|"WEB-FRONTEND-015\nScenario: reduced motion disables animation"| R15[[WEB-FRONTEND-015]]
```

## App.tsx — `useStreamFeed`, `renderRunStatus`, `App`

```mermaid
flowchart TD
    A(["App"]) --> B["useProject(); useStreamFeed(runId)"]
    B --> C["pruneSelection(selected, parts)"]
    C --> D{"streamStatus"}
    D -->|reconnecting| E["ReconnectingBanner"]
    D -->|lost| F["ConnectionLostCallout (Retry now / Stay offline)"]
    D -->|other| G["no banner"]
    B --> H{"config.has_key?"}
    H -->|no| I["NoKeyCallout; composer disabled"]
    H -->|yes| J["composer enabled unless sending"]
    B --> K{"run finished budget?"}
    K -->|yes| L["BudgetCallout"]
    B --> M["Chat + Viewport + StepDrawer"]
    M --> N["selection chip '@id name' sent as context"]
    B --> U["useVerification(verificationApi, project.id, currentRevision.number, finishedRuns)"]
    U --> TB["TopBar verification={answer}: chip beside Rev.NN"]
    M --> Q{"Viewport onAsk?"}
    Q -->|yes| R["setDraft({text: 'Tell me about this part.'}); composer text replaced and focused, nothing sent"]
    E -.->|"WEB-FRONTEND-012\nScenario: reconnect banner"| R12[[WEB-FRONTEND-012]]
    F -.->|"WEB-FRONTEND-012\nScenario: lost callout"| R12
    I -.->|"WEB-FRONTEND-011\nScenario: no-key state"| R11[[WEB-FRONTEND-011]]
    L -.->|"WEB-FRONTEND-013\nScenario: budget callout"| R13[[WEB-FRONTEND-013]]
    N -.->|"WEB-FRONTEND-010\nScenario: @P-001 context chip"| R10[[WEB-FRONTEND-010]]
    M -.->|"WEB-FRONTEND-001\nScenario: shell renders chat + viewport"| R1[[WEB-FRONTEND-001]]
    R -.->|"WEB-FRONTEND-020\nScenario: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    TB -.->|"WEB-FRONTEND-034\nScenario S4 a run ending refreshes the chip"| R34a[[WEB-FRONTEND-034]]
```

## viewport/pruneSelection.ts

```mermaid
flowchart TD
    A(["pruneSelection(selected, parts)"]) --> B{"selected id still in parts?"}
    B -->|yes| C(["keep selection"])
    B -->|no| D(["clear selection"])
    C -.->|"WEB-FRONTEND-010\nScenario: selection kept across revision"| R10[[WEB-FRONTEND-010]]
    D -.->|"WEB-FRONTEND-010\nScenario: removed part clears selection"| R10
```

## viewport/useRevisionTransition.ts

```mermaid
flowchart TD
    A(["useRevisionTransition(parts, reducedMotion)"]) --> B{"parts changed vs `to`?"}
    B -->|no| C(["return to, no transition"])
    B -->|yes| D{"reducedMotion?"}
    D -->|yes| E["swap immediately, from = null"]
    D -->|no| F["from = old parts; progress 0 -> 1 via tick (rAF)"]
    F --> G{"progress >= 1?"}
    G -->|no| F
    G -->|yes| H(["from = null"])
    E --> I(["to = new parts"])
    H --> I
    F -.->|"WEB-FRONTEND-009\nScenario: revision cross-fade"| R9[[WEB-FRONTEND-009]]
    E -.->|"WEB-FRONTEND-015\nScenario: reduced motion swaps instantly"| R15[[WEB-FRONTEND-015]]
```

## viewport/Viewport.tsx and PartsScene.tsx

```mermaid
flowchart TD
    A(["Viewport(parts, selected, onSelect, onClear, revisionError, onAsk)"]) --> B{"parts empty?"}
    B -->|yes| C["empty-state hint"]
    B -->|no| D["Canvas + PartsScene(to)"]
    D --> E{"transition from != null?"}
    E -->|yes| F["PartsScene(from, non-interactive, fading out)"]
    D --> G["partToMesh(part) -> position, size"]
    D --> H{"click on mesh / background?"}
    H -->|mesh| I["onSelect(part.id)"]
    H -->|background| J["onSelect(null)"]
    A --> K{"revisionError?"}
    K -->|yes| L["alert: revision failed to load"]
    A --> M{"selected part in to?"}
    M -->|yes| N["SelectionCard(part, onClear, onAsk) in a polite live region"]
    A --> O{"selection set and Escape pressed?"}
    O -->|yes| P["onClear()"]
    C -.->|"WEB-FRONTEND-009\nScenario: empty scene"| R9[[WEB-FRONTEND-009]]
    G -.->|"WEB-FRONTEND-009\nScenario: partToMesh maps millimetres"| R9
    L -.->|"WEB-FRONTEND-009\nScenario: failed revision keeps previous scene"| R9
    I -.->|"WEB-FRONTEND-010\nScenario: select part"| R10[[WEB-FRONTEND-010]]
    J -.->|"WEB-FRONTEND-010\nScenario: clear selection"| R10
    N -.->|"WEB-FRONTEND-010\nScenario: Click selects, click away clears"| R10
```

## viewport/SelectionCard.tsx

```mermaid
flowchart TD
    A(["SelectionCard(part, onClear, onAsk)"]) --> B["name, id in monospace, material, size in mm"]
    A --> C["close button: onClear"]
    A --> D{"onAsk given?"}
    D -->|yes| E["'Ask about this' button: onAsk"]
    D -->|no| F["no button"]
    B -.->|"WEB-FRONTEND-010\nScenario: Click selects, click away clears"| R10[[WEB-FRONTEND-010]]
    E -.->|"WEB-FRONTEND-020\nScenario: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
```

## components/Chat — `Chat`, `RunEntry`, `RunCard`, `StepLine`, `format.ts`

```mermaid
flowchart TD
    A(["Chat(transcript, feed)"]) --> B["render transcript items"]
    B --> C{"item kind"}
    C -->|user| D["UserMessage"]
    C -->|assistant| E["AssistantMessage"]
    C -->|run| F["RunEntry -> RunCard"]
    F --> G["StatusBadge(status)"]
    F --> H["steps -> StepLine each; summarize(output); stepDuration"]
    H --> V{"isVerificationStep(step)?"}
    V -->|yes| W["VerdictPill(report.verdict) beside the summary; never stale"]
    V -->|"running, error or other step"| X["no pill"]
    F --> I{"run failed?"}
    I -->|yes| J["alert with error class name"]
    F --> K{"revision created?"}
    K -->|yes| L["revision line 'rev N'"]
    F --> M["'Show steps' opens StepDrawer"]
    A --> N{"run produced no text?"}
    N -->|yes| O["card only, no assistant bubble"]
    E -.->|"WEB-FRONTEND-008\nScenario: streaming answer"| R8[[WEB-FRONTEND-008]]
    O -.->|"WEB-FRONTEND-008\nScenario: run without text"| R8
    H -.->|"WEB-FRONTEND-006\nScenario: run card steps"| R6[[WEB-FRONTEND-006]]
    J -.->|"WEB-FRONTEND-006\nScenario: error alert"| R6
    L -.->|"WEB-FRONTEND-006\nScenario: revision line"| R6
    M -.->|"WEB-FRONTEND-007\nScenario: drawer opens"| R7[[WEB-FRONTEND-007]]
    W -.->|"WEB-FRONTEND-032\nScenario S1 pill next to the summary, S2 repair then pass"| R32[[WEB-FRONTEND-032]]
    X -.->|"WEB-FRONTEND-032\nScenario S3 running, errored and ordinary steps have no pill"| R32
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
    I -->|yes| J["Stop button: onStop"]
    A --> K{"alert / chip?"}
    K -->|alert| L["role=alert message"]
    K -->|chip| M["removable chip '@id name'"]
    G -.->|"WEB-FRONTEND-003\nScenario: send, clear on success, keep draft on failure"| R3[[WEB-FRONTEND-003]]
    H -.->|"WEB-FRONTEND-003\nScenario: locked while run in flight"| R3
    B1 -.->|"WEB-FRONTEND-020\nScenario: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    M -.->|"WEB-FRONTEND-010\nScenario: Selection becomes message context"| R10[[WEB-FRONTEND-010]]
```

## components/StepDrawer.tsx

```mermaid
flowchart TD
    A(["StepDrawer(step, events, trigger, onClose)"]) --> B["focus the panel; cleanup refocuses trigger"]
    B --> C["Escape key listener"]
    C --> D{"Escape or close button?"}
    D -->|yes| E["onClose; focus returns to the step line"]
    B --> F{"tab"}
    F -->|raw| G["events filtered by step id as JSON"]
    F -->|details| H["status and duration facts"]
    H --> I{"isVerificationStep(step)?"}
    I -->|yes| J["ChecksList(report): revision, verdict pill, summary, one item per check"]
    I -->|no| K["no checks section"]
    J --> L["input, output and error blocks"]
    K --> L

    G -.->|"WEB-FRONTEND-007\nScenario: Raw tab"| R7[[WEB-FRONTEND-007]]
    E -.->|"WEB-FRONTEND-007\nScenario: Escape closes and restores focus"| R7
    J -.->|"WEB-FRONTEND-033\nScenario S1 checks are listed in report order"| R33[[WEB-FRONTEND-033]]
    K -.->|"WEB-FRONTEND-033\nScenario S2 other steps keep the old drawer"| R33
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

## verification/report.ts — `parseVerificationReport`, `isVerificationStep`

```mermaid
flowchart TD
    A(["parseVerificationReport(output)"]) --> B{"plain object?"}
    B -->|no| N(["null"])
    B -->|yes| C{"revision_number number, summary string, stale boolean?"}
    C -->|no| N
    C -->|yes| D{"verdict in PASS, REPAIR, INCONCLUSIVE and checks an array?"}
    D -->|no| N
    D -->|yes| E["parseCheck each: id, status in the six statuses, required, message, part_ids strings"]
    E --> F{"any check null?"}
    F -->|yes| N
    F -->|no| G(["typed report; extra fields such as details and revision_id dropped"])

    S(["isVerificationStep(step)"]) --> T{"name is verify_design and status ok?"}
    T -->|no| U(["false"])
    T -->|yes| V{"output parses as a report?"}
    V -->|yes| W(["true; step kind is irrelevant"])
    V -->|no| U

    r30a[["WEB-FRONTEND-030"]]
    G -.->|"WEB-FRONTEND-030<br/>S1 A valid report parses, extra fields are ignored"| r30a
    N -.->|"WEB-FRONTEND-030<br/>S2 Anything that is not a report is null"| r30a
    W -.->|"WEB-FRONTEND-030<br/>S3 Only successful verify_design steps with a report count"| r30a
    U -.->|"WEB-FRONTEND-030<br/>S3 Only successful verify_design steps with a report count"| r30a
```

## verification/VerdictPill.tsx — `VerdictPill`, `CheckStatusBadge`

```mermaid
flowchart TD
    A(["VerdictPill(verdict, revision)"]) --> B["look = VERDICT_LOOK[verdict]: one icon and one tone per state"]
    B --> C["status status--tone: icon (aria-hidden) + t('verdict.' + verdict)"]
    C --> D{"verdict is stale and revision given?"}
    D -->|yes| E["struck-through Rev.NN + sr-only 'out of date'"]
    D -->|no| F["no revision text"]
    G(["CheckStatusBadge(status)"]) --> H["look = CHECK_LOOK[status]: icon + t('check.status.' + status)"]

    r31[["WEB-FRONTEND-031"]]
    r35[["WEB-FRONTEND-035"]]
    B -.->|"WEB-FRONTEND-031<br/>S1 Each verdict has its own shape and label"| r31
    E -.->|"WEB-FRONTEND-031<br/>S2 The stale and not-verified variants"| r31
    B -.->|"WEB-FRONTEND-031<br/>S3 Tone classes are backed by the design tokens"| r31
    C -.->|"WEB-FRONTEND-035<br/>S1 Pills are never colour-only and use the catalog"| r35
    H -.->|"WEB-FRONTEND-035<br/>S1 Pills are never colour-only and use the catalog"| r35
```

## verification/ChecksList.tsx — `ChecksList`

```mermaid
flowchart TD
    A(["ChecksList(report)"]) --> B["facts: revision Rev.NN and VerdictPill(report.verdict); summary text"]
    B --> C["ordered list, one li per check in report order"]
    C --> D["check id, CheckStatusBadge, 'required' label when required, message"]
    D --> E{"part_ids non-empty?"}
    E -->|yes| F["part ids line"]
    E -->|no| G["no parts line"]

    r33[["WEB-FRONTEND-033"]]
    C -.->|"WEB-FRONTEND-033<br/>S1 Checks are listed in report order"| r33
```

## verification/useVerification.ts — `useVerification`

```mermaid
flowchart TD
    A(["useVerification(api, projectId, revisionNumber, runsFinished)"]) --> B{"projectId or revisionNumber null?"}
    B -->|yes| C["no request; returns null"]
    B -->|no| D["effect on api, projectId, revisionNumber, runsFinished: ++latest; getVerification(projectId)"]
    D --> E{"response and still the latest request?"}
    E -->|yes| F["setAnswer(answer)"]
    E -->|"older request"| G["dropped"]
    D --> H{"request failed?"}
    H -->|yes| I["keep the last good answer, no alert"]

    r34[["WEB-FRONTEND-034"]]
    F -.->|"WEB-FRONTEND-034<br/>S1 A current report shows its verdict, S2 A newer revision turns the chip stale"| r34
    C -.->|"WEB-FRONTEND-034<br/>S3 No report and no revision"| r34
    I -.->|"WEB-FRONTEND-034<br/>S4 A run ending refreshes the chip, failures keep the last value"| r34
```

## components/TopBar.tsx — `VerificationChip`

```mermaid
flowchart TD
    A(["TopBar(projectName, revisionNumber, verification)"]) --> B{"revisionNumber is null?"}
    B -->|yes| C["no verification region"]
    B -->|no| D["span role=status aria-label 'verification' after Rev.NN"]
    D --> E{"verification answer present?"}
    E -->|no| F["region stays empty while loading"]
    E -->|yes| G{"answer.report is null?"}
    G -->|yes| H["VerdictPill none (Not verified)"]
    G -->|no| I{"answer.stale?"}
    I -->|yes| J["VerdictPill stale with the report's revision"]
    I -->|no| K["VerdictPill with report.verdict"]

    r34t[["WEB-FRONTEND-034"]]
    K -.->|"WEB-FRONTEND-034<br/>S1 A current report shows its verdict"| r34t
    J -.->|"WEB-FRONTEND-034<br/>S2 A newer revision turns the chip stale"| r34t
    H -.->|"WEB-FRONTEND-034<br/>S3 No report and no revision"| r34t
    C -.->|"WEB-FRONTEND-034<br/>S3 No report and no revision"| r34t
```

## i18n/t.ts — `t`, `setCatalog`

```mermaid
flowchart TD
    A(["t(key, vars)"]) --> B{"key in catalog?"}
    B -->|yes| C["template = catalog[key]"]
    B -->|no| D["template = key"]
    C --> E["replace {name} with vars"]
    D --> E
    E --> F(["string"])
    G(["setCatalog(c)"]) --> H["swap active catalog"]
    C -.->|"WEB-FRONTEND-016\nScenario: strings come from catalog"| R16[[WEB-FRONTEND-016]]
    H -.->|"WEB-FRONTEND-016\nScenario: swapping catalog changes UI text"| R16
```

## Known gaps

- `parseFrame`: malformed-JSON frame is dropped silently; no scenario (`shortcut:` comment in code).
- `subscribeRun`: non-OK response / missing body throws, and CRLF normalisation — neither has a scenario.
- `Viewport` / the keyboard path to select a part is missing: parts are selectable only by pointer (the canvas is `role="img"`); Escape-to-clear is in the WEB-FRONTEND-010 requirement text but has no scenario.
- `Composer` / a `draft` with the same text as the current input, a draft arriving while a message is being sent, and the Stop button path have no scenario of their own; `SelectionCard` / the `onAsk`-absent branch has none.
- `useProject.send` returns `false` when data is not loaded yet; `describe()` falls back to `error.generic`; `cancel` error path — none has a scenario.
- `useVerification` / a response superseded by a newer request is dropped; it has a test without a scenario ID (`useVerification.test.tsx`), WEB-FRONTEND-034 names only S1–S4.
- `App` / the REPAIR-then-PASS sequence across step lines and the chip is covered by an App test without a scenario ID; it combines 032.S2 and 034.S4.
- `TopBar` / `.topbar__verification` renders an empty `role="status"` region while the first answer is loading; no scenario pins this.
- `VerdictPill` / `check.status.*` and `verdict.*` keys are catalog-backed (035.S1) but nothing checks contrast of the tone classes beyond token existence (031.S3); rendering was never viewed.
- Browser rendering, focus, 44 px targets and the WebGL cross-fade were never checked visually (tasks G.5/G.6 open); pill and chip layout and the struck-through revision are unseen too.
