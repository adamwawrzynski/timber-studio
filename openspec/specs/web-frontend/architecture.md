# web-frontend — Code Paths

Generated from the code in `web/src/`, annotated with requirement/scenario IDs from `spec.md`. Regenerated on each run; put manual notes in the spec's requirement text.

Not diagrammed (purely presentational, no branches beyond rendering props): `UserMessage`, `ReconnectingBanner` (a single `attempt`/`MAX_ATTEMPTS` label, `MAX_ATTEMPTS` imported from `state/useRunStream.ts`), `TopBar` tab rendering (its verification chip is diagrammed below), `ViewportControls` (one `OrbitControls` with `mouseButtonsFor(tool)`), `Toolbar`, `ViewControls`, `ExplodeSlider`, `ShortcutsHelp` (props in, buttons out), `CameraRig` (imperative camera moves built from `cameraMath`), `sceneTheme`, `partBounds`, CSS/token files. WEB-FRONTEND-019 (coverage scanner) lives in `scripts/check_requirement_coverage.py`, outside `web/src`.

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

## viewport/Viewport.tsx — `Viewport`

```mermaid
flowchart TD
    A(["Viewport(parts, selectedId, handlers, projectId, revisionNumber, optional lock / parts-list handlers)"]) --> B["useRevisionTransition(layer): to / from layers"]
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
    A --> P{"parts empty?"}
    P -->|yes| P1["empty-state text; explode slider hidden"]
    P -->|no| P2["Toolbar, ViewControls, ExplodeSlider"]
    A --> R{"revisionError?"}
    R -->|yes| R1["role=alert: revision failed, previous scene stays"]
    A --> Q{"selected part in to?"}
    Q -->|yes| Q1["SelectionCard: Ask / Isolate / Lock (lock only with a handler)"]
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
    Q1 -.->|"WEB-FRONTEND-123\nScenario S2: Lock is a supplied slot"| R123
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

## viewport/SelectionCard.tsx

```mermaid
flowchart TD
    A(["SelectionCard(part, onClear, onAsk, isolated, onIsolate, lock)"]) --> B["name, id in monospace, material, size in mm"]
    A --> C["close button: onClear"]
    A --> D{"onAsk given?"}
    D -->|yes| E["'Ask about this' button"]
    D -->|no| F["no button"]
    A --> G{"onIsolate given?"}
    G -->|yes| H["Isolate toggle, aria-pressed = isolated"]
    A --> I{"lock given?"}
    I -->|yes| J["Lock toggle, aria-pressed = lock.locked"]
    I -->|no| K["no Lock button"]
    B -.->|"WEB-FRONTEND-010\nScenario S1: card shows the part details"| R10[[WEB-FRONTEND-010]]
    E -.->|"WEB-FRONTEND-020\nScenario S1: Ask about this prefills the composer"| R20[[WEB-FRONTEND-020]]
    H -.->|"WEB-FRONTEND-123\nScenario S1: Isolate"| R123[[WEB-FRONTEND-123]]
    J -.->|"WEB-FRONTEND-123\nScenario S2: Lock only with a handler"| R123
    K -.->|"WEB-FRONTEND-123\nScenario S2: Lock absent without a handler"| R123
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
