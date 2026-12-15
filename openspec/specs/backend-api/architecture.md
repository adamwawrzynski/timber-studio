# backend-api — Code Paths

Diagram of `src/domain/events.py`, `src/store/sqlite.py`, `src/api/app.py`, `src/api/manager.py`, `src/api/routes.py`,
`src/api/geometry_routes.py`, `src/api/verification_routes.py`, annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class that has branching
logic, in source order. Left out as pass-through or data-only: `src/domain/models.py` (pydantic models; `Part` validation is
BACKEND-API-001.S1/S2), `src/api/runs.py` (`Settings`, `RunContext`, `ProjectHandle`, `AgentRunner` types), `_Handle` in
`manager.py` (delegates to `Store`), and the route functions `health` (BACKEND-API-004.S1), `create_project`
(blank name rejected by `NonBlank` → 422, BACKEND-API-005.S2), `list_messages`, `list_revisions`, `list_runs` and `get_run`
(all only call `_project_or_404` / `_run_or_404` and the store; BACKEND-API-005.S6, 005.S5, 012.S1/S2, 009.S1–S3).

## `AgentEvent._typed_payload` (`src/domain/events.py`)

```mermaid
flowchart TD
    start(["AgentEvent built from data"]) --> isdict{"data is a dict whose payload is a dict?"}
    isdict -- "no" --> passthrough["return data unchanged (payload must already be a model)"]
    isdict -- "yes" --> lookup{"EVENT_PAYLOADS has a model for data.type? (8 types incl. decision.recorded)"}
    lookup -- "no" --> notyped["return data unchanged"]
    notyped --> literal["type Literal rejects the unknown type"]
    literal --> rej1(["ValidationError"])
    lookup -- "yes" --> validate["model.model_validate(payload): new fields decision_id / revision_id default to None, phase must be one of the 7 names or null"]
    validate --> ok{"payload valid?"}
    ok -- "yes" --> typed(["AgentEvent with typed payload"])
    ok -- "no (missing field or bad enum)" --> rej2(["ValidationError"])

    req1S3[["BACKEND-API-001"]]
    req1S4[["BACKEND-API-001"]]
    req100a[["BACKEND-API-100"]]
    req100b[["BACKEND-API-100"]]
    typed -.->|"BACKEND-API-001<br/>S3 Event payload is validated per type"| req1S3
    literal -.->|"BACKEND-API-001<br/>S4 Unknown type or malformed payload is rejected"| req1S4
    rej2 -.->|"BACKEND-API-001<br/>S4 Unknown type or malformed payload is rejected"| req1S4
    typed -.->|"BACKEND-API-100<br/>S1 New fields validate (unknown phase lands in rej2)"| req100a
    validate -.->|"BACKEND-API-100<br/>S2 Old stored events still load (defaults)"| req100b
```

## `Store` (`src/store/sqlite.py`)

```mermaid
flowchart TD
    subgraph init["__init__"]
        i1(["Store(path)"]) --> i2["sqlite3.connect, check_same_thread=False"]
        i2 --> i3["executescript(SCHEMA): CREATE TABLE IF NOT EXISTS"]
        i3 --> i4(["store ready; file DB keeps its rows when reopened"])
    end

    subgraph append["append_event(run_id, type, payload)"]
        a1(["append_event"]) --> a2{"run row exists?"}
        a2 -- "no" --> a3(["raise KeyError"])
        a2 -- "yes" --> a4{"run status is running?"}
        a4 -- "no (already finished)" --> a5(["raise ValueError, nothing stored"])
        a4 -- "yes" --> a6["seq = MAX(seq) + 1"]
        a6 --> a7{"AgentEvent(...) validates?"}
        a7 -- "no" --> a8(["ValidationError, transaction rolls back, seq not consumed"])
        a7 -- "yes" --> a9["INSERT into events"]
        a9 --> a10{"type is run.finished?"}
        a10 -- "yes" --> a11["UPDATE runs SET status = payload.status"]
        a10 -- "no" --> a12(["return event"])
        a11 --> a12
    end

    subgraph listev["list_events(run_id, after)"]
        l1(["list_events"]) --> l2{"run exists?"}
        l2 -- "no" --> l3(["return empty list"])
        l2 -- "yes" --> l4(["return events with seq greater than after, ordered by seq (old rows validate through the same defaults)"])
    end

    subgraph revs["allocate_part_id / create_revision / get_revision / current_revision"]
        r1(["allocate_part_id"]) --> r1a{"project row exists?"}
        r1a -- "no" --> r1b(["raise KeyError(project_id), no row changed"])
        r1a -- "yes" --> r2["read next_part_seq, store +1"]
        r2 --> r3(["return P-nnn, never reused"])
        r4(["create_revision"]) --> r4a{"project exists?"}
        r4a -- "no" --> r4b(["raise KeyError(project_id), no revision stored"])
        r4a -- "yes" --> r5["number = MAX(number) + 1 per project; INSERT parts_json snapshot"]
        r5 --> r6(["return Revision"])
        r7(["get_revision / current_revision"]) --> r8{"row found?"}
        r8 -- "no" --> r9(["return None"])
        r8 -- "yes" --> r10(["Revision parsed from the stored parts_json"])
    end

    subgraph runs["create_run / get_run / list_runs / active_run_id / running_run_ids"]
        u1(["create_run"]) --> u2["INSERT runs with status running"]
        u2 --> u3(["return run id"])
        u4(["list_runs"]) --> u5(["runs of the project in insertion order"])
        u6(["active_run_id"]) --> u7{"a running run exists?"}
        u7 -- "yes" --> u8(["its id"])
        u7 -- "no" --> u9(["None"])
    end

    req2a[["BACKEND-API-002"]]
    req2b[["BACKEND-API-002"]]
    req2c[["BACKEND-API-002"]]
    req2d[["BACKEND-API-002"]]
    req2e[["BACKEND-API-002"]]
    req100c[["BACKEND-API-100"]]
    req3a[["BACKEND-API-003"]]
    req3b[["BACKEND-API-003"]]
    req3c[["BACKEND-API-003"]]
    req3d[["BACKEND-API-003"]]
    req6[["BACKEND-API-006"]]
    req20a[["BACKEND-API-020"]]
    req20b[["BACKEND-API-020"]]
    req23a[["BACKEND-API-023"]]
    req23b[["BACKEND-API-023"]]
    i4 -.->|"BACKEND-API-002<br/>S3 Events survive reopening the database"| req2a
    a12 -.->|"BACKEND-API-002<br/>S1 Sequence numbers are gap-free per run"| req2b
    a8 -.->|"BACKEND-API-002<br/>S4 Invalid event is not stored"| req2c
    a11 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2d
    a5 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2d
    l4 -.->|"BACKEND-API-002<br/>S2 Listing after a sequence number"| req2e
    l4 -.->|"BACKEND-API-100<br/>S3 Decision events replay in order"| req100c
    r3 -.->|"BACKEND-API-003<br/>S4 Part ids are never reused"| req3a
    r6 -.->|"BACKEND-API-003<br/>S3 Revision numbers per project"| req3b
    r10 -.->|"BACKEND-API-003<br/>S5 Stored revisions are immutable snapshots"| req3c
    a3 -.->|"BACKEND-API-020<br/>S1 Append to an unknown run"| req20a
    l3 -.->|"BACKEND-API-020<br/>S2 List events of an unknown run"| req20b
    r1b -.->|"BACKEND-API-023<br/>S2 Part id for an unknown project"| req23b
    r4b -.->|"BACKEND-API-023<br/>S1 Revision for an unknown project"| req23a
    u5 -.->|"BACKEND-API-003<br/>S6 Runs are listed oldest first with their status"| req3d
    u9 -.->|"BACKEND-API-006<br/>S5 A finished run frees the project"| req6
```

## `create_app` (`src/api/app.py`)

```mermaid
flowchart TD
    c1(["create_app(db_path, settings, runner, cancel_grace_s, kernel)"]) --> c2["settings = settings or Settings()"]
    c2 --> c3["Store(db_path); RunManager(store, settings, runner, grace)"]
    c3 --> c4["manager.recover_interrupted()"]
    c4 --> c5["include_router(router, prefix /api)"]
    c5 --> c6["include_router(make_geometry_router(store, kernel), prefix /api)"]
    c6 --> c7["include_router(make_verification_router(store), prefix /api)"]
    c7 --> c8(["FastAPI app"])

    req8[["BACKEND-API-008"]]
    c4 -.->|"BACKEND-API-008<br/>S5 Interrupted runs are closed on startup"| req8
    reqg[["GEOMETRY-007"]]
    c6 -.->|"GEOMETRY-007<br/>S3 No usable kernel (kernel=None is mounted, answers 503)"| reqg
    reqv[["VERIFY-008"]]
    c7 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| reqv
```

## `RunManager` (`src/api/manager.py`)

```mermaid
flowchart TD
    subgraph emit["emit(run_id, type, payload) and subscribe / unsubscribe"]
        e1(["emit"]) --> e2["store.append_event (persist first)"]
        e2 --> e3{"append raised?"}
        e3 -- "yes (invalid payload, run already finished)" --> e4(["exception goes back to the runner, no gap in seq"])
        e3 -- "no" --> e5{"type is assistant.message?"}
        e5 -- "yes" --> e6["store.add_message(assistant, text, run_id)"]
        e5 -- "no" --> e7["publish"]
        e6 --> e7
        e7 --> e8(["put_nowait on every subscriber queue, return event"])
        e9(["subscribe"]) --> e10(["new queue registered for the run"])
        e11(["unsubscribe"]) --> e12{"no queues left?"}
        e12 -- "yes" --> e13(["drop the run entry"])
        e12 -- "no" --> e14(["keep the entry"])
    end

    subgraph start["start_run(project_id, message)"]
        s1(["start_run"]) --> s2["create_run, add_message(user, run_id)"]
        s2 --> s3["emit run.started (provider, model from Settings)"]
        s3 --> s4["create cancel Event; asyncio.create_task(_supervise)"]
        s4 --> s5(["return run_id; task forgotten when done"])
    end

    subgraph cancelreq["request_cancel(run_id)"]
        q1(["request_cancel"]) --> q2{"run exists, status running and has a cancel flag?"}
        q2 -- "no" --> q3(["return False"])
        q2 -- "yes" --> q4["set the cancel flag"]
        q4 --> q5(["return True"])
    end

    subgraph sup["_supervise(run_id, project_id, message)"]
        v1(["_supervise"]) --> v2{"runner configured?"}
        v2 -- "no" --> v3["error = no agent runner is configured"]
        v2 -- "yes" --> v4["build RunContext (emit, cancelled, project handle)"]
        v4 --> v5["_run_runner"]
        v5 --> v6{"raised?"}
        v6 -- "yes" --> v7["status failed, error = exception class name only"]
        v6 -- "no" --> v8["status, error from _run_runner"]
        v3 --> v9["finally: ensure_finished; drop cancel flag"]
        v7 --> v9
        v8 --> v9
        v9 --> v10(["supervisor ends"])
    end

    subgraph runr["_run_runner(runner, ctx, cancel)"]
        w1(["_run_runner"]) --> w2["start runner task and a cancel-wait task; wait for the first"]
        w2 --> w3{"runner task finished?"}
        w3 -- "yes" --> w6
        w3 -- "no (cancel requested)" --> w4["wait up to cancel_grace_s"]
        w4 --> w5{"finished within grace?"}
        w5 -- "no" --> w5a["task.cancel(), wait for it to unwind"]
        w5 -- "yes" --> w6
        w5a --> w6{"cancel flag set?"}
        w6 -- "yes" --> w7(["cancelled"])
        w6 -- "no" --> w8{"task was cancelled by something else?"}
        w8 -- "yes" --> w9(["cancelled"])
        w8 -- "no" --> w10{"task raised?"}
        w10 -- "yes" --> w11(["failed, error = exception class name"])
        w10 -- "no" --> w12(["failed, error = the agent ended without finishing"])
    end

    subgraph fin["ensure_finished(run_id, status, error) and recover_interrupted"]
        f1(["ensure_finished"]) --> f2{"run missing or already finished by the runner?"}
        f2 -- "yes" --> f3(["add nothing"])
        f2 -- "no" --> f4["find step.started without step.finished"]
        f4 --> f5["emit step.finished error 'closed by backend' for each, duration from step.started"]
        f5 --> f6["emit run.finished with status, error and usage totals"]
        f6 --> f7(["exactly one run.finished"])
        f8(["recover_interrupted"]) --> f9["for each run still running: ensure_finished(failed, interrupted by a server restart)"]
    end

    req6[["BACKEND-API-006"]]
    req7a[["BACKEND-API-007"]]
    req7b[["BACKEND-API-007"]]
    req7c[["BACKEND-API-007"]]
    req8a[["BACKEND-API-008"]]
    req8b[["BACKEND-API-008"]]
    req8c[["BACKEND-API-008"]]
    req8d[["BACKEND-API-008"]]
    req8e[["BACKEND-API-008"]]
    req8f[["BACKEND-API-008"]]
    req11a[["BACKEND-API-011"]]
    req11b[["BACKEND-API-011"]]
    req11c[["BACKEND-API-011"]]
    req11d[["BACKEND-API-011"]]
    req22a[["BACKEND-API-022"]]
    req22b[["BACKEND-API-022"]]
    req22c[["BACKEND-API-022"]]
    s5 -.->|"BACKEND-API-007<br/>S1 run.started comes first"| req7a
    e8 -.->|"BACKEND-API-007<br/>S2 Persisted before published"| req7b
    e6 -.->|"BACKEND-API-007<br/>S3 Assistant message is stored in the chat"| req7c
    e4 -.->|"BACKEND-API-007<br/>S4 Invalid emitted event does not break the run"| req7a
    s2 -.->|"BACKEND-API-006<br/>S1 Run is accepted and the message stored first"| req6
    v7 -.->|"BACKEND-API-008<br/>S1 Runner raises"| req8a
    w12 -.->|"BACKEND-API-008<br/>S2 Runner returns without finishing"| req8b
    f5 -.->|"BACKEND-API-008<br/>S3 Open steps are closed"| req8c
    v3 -.->|"BACKEND-API-008<br/>S4 No runner configured"| req8d
    f9 -.->|"BACKEND-API-008<br/>S5 Interrupted runs are closed on startup"| req8e
    f3 -.->|"BACKEND-API-008<br/>S6 Runner raises after finishing"| req8f
    q5 -.->|"BACKEND-API-011<br/>S1 Cooperative cancel"| req11a
    w7 -.->|"BACKEND-API-011<br/>S2 Unresponsive runner is cancelled by the backend"| req11b
    f3 -.->|"BACKEND-API-011<br/>S5 Runner finishes itself during forced cancel"| req11c
    q3 -.->|"BACKEND-API-011<br/>S3 Cancel after finish is a no-op"| req11d
    q3 -.->|"BACKEND-API-022<br/>S1 Running in the database but not in this process"| req22a
    w9 -.->|"BACKEND-API-022<br/>S2 Runner cancelled from outside"| req22b
    f3 -.->|"BACKEND-API-022<br/>S3 ensure_finished on an unknown run"| req22c
```

## `_project_or_404` (`src/api/routes.py`; `_run_or_404` has the same shape)

```mermaid
flowchart TD
    p1(["_project_or_404(project_id)"]) --> p2{"store.get_project found it?"}
    p2 -- "no" --> p3(["HTTPException 404, detail = project not found"])
    p2 -- "yes" --> p4(["return the Project"])

    req5[["BACKEND-API-005"]]
    req9[["BACKEND-API-009"]]
    p3 -.->|"BACKEND-API-005<br/>S4 Unknown project returns 404"| req5
    p3 -.->|"BACKEND-API-009<br/>S3 Unknown run (via _run_or_404)"| req9
```

## `config` (`src/api/routes.py`, payload in `src/settings/runtime.py::config_payload`)

```mermaid
flowchart TD
    k1(["GET /config"]) --> k2{"provider is scripted?"}
    k2 -- "yes" --> k3(["has_key = true"])
    k2 -- "no (anthropic or openai)" --> k4{"memory key or environment key for the provider?"}
    k4 -- "yes" --> k5(["has_key = true, key_storage = memory or environment, key itself never returned"])
    k4 -- "no" --> k6(["has_key = false, key_storage = null"])
    k3 --> k7["add model, autonomy, limits, capabilities (live_agent, byok, custom_code)"]
    k5 --> k7
    k6 --> k7

    req4a[["BACKEND-API-004"]]
    req4b[["BACKEND-API-004"]]
    req4c[["BACKEND-API-004"]]
    req21k[["AGENT-LOOP-021"]]
    k3 -.->|"BACKEND-API-004<br/>S2 Scripted provider config"| req4a
    k6 -.->|"BACKEND-API-004<br/>S3 Anthropic without a key"| req4b
    k5 -.->|"BACKEND-API-004<br/>S4 Anthropic with a key never leaks it"| req4c
    k6 -.->|"AGENT-LOOP-021 (OpenAI)<br/>S1 OpenAI without a key fails the run cleanly"| req21k
    k5 -.->|"AGENT-LOOP-021 (OpenAI)<br/>S2 Key present is reported"| req21k
```

## `get_revision` (`src/api/routes.py`)

```mermaid
flowchart TD
    g1(["GET /projects/id/revisions/number"]) --> g2["_project_or_404"]
    g2 --> g3{"project exists?"}
    g3 -- "no" --> g4(["404"])
    g3 -- "yes" --> g5{"revision number exists?"}
    g5 -- "no" --> g6(["404, revision not found"])
    g5 -- "yes" --> g7(["full Revision with parts"])

    req5a[["BACKEND-API-005"]]
    g4 -.->|"BACKEND-API-005<br/>S4 Unknown project returns 404"| req5a
    g6 -.->|"BACKEND-API-005<br/>S5 Revision listing and fetch"| req5a
    g7 -.->|"BACKEND-API-005<br/>S5 Revision listing and fetch"| req5a
```

## `start_run` (`src/api/routes.py`)

```mermaid
flowchart TD
    t1(["POST /projects/id/runs"]) --> t2{"body.message non-blank (NewRun)?"}
    t2 -- "no" --> t3(["422"])
    t2 -- "yes" --> t4["_project_or_404"]
    t4 --> t5{"project exists?"}
    t5 -- "no" --> t6(["404"])
    t5 -- "yes" --> t5b{"run_blocker: live_agent off, or the provider key tested invalid?"}
    t5b -- "yes" --> t5c(["403 or 422 with a reason (SETTINGS-003, SETTINGS-004)"])
    t5b -- "no" --> t7{"store.active_run_id is set?"}
    t7 -- "yes" --> t8(["409, a run is already active"])
    t7 -- "no" --> t9["manager.start_run (no await between check and insert)"]
    t9 --> t10(["202 with run_id"])

    req6a[["BACKEND-API-006"]]
    req6b[["BACKEND-API-006"]]
    req6c[["BACKEND-API-006"]]
    req6d[["BACKEND-API-006"]]
    req6e[["BACKEND-API-006"]]
    t10 -.->|"BACKEND-API-006<br/>S1 Run is accepted and the message stored first"| req6a
    t10 -.->|"BACKEND-API-006<br/>S6 The stored user message carries the run id"| req6e
    t6 -.->|"BACKEND-API-006<br/>S2 Unknown project"| req6b
    t3 -.->|"BACKEND-API-006<br/>S3 Blank message is rejected"| req6c
    t8 -.->|"BACKEND-API-006<br/>S4 Second concurrent run is refused"| req6d
```

## `cancel_run` (`src/api/routes.py`)

```mermaid
flowchart TD
    x1(["POST /runs/id/cancel"]) --> x2["_run_or_404"]
    x2 --> x3{"run exists?"}
    x3 -- "no" --> x4(["404"])
    x3 -- "yes" --> x5{"manager.request_cancel returned True?"}
    x5 -- "yes" --> x6(["202"])
    x5 -- "no" --> x7(["200, no event appended"])

    req11a[["BACKEND-API-011"]]
    req11b[["BACKEND-API-011"]]
    req11c[["BACKEND-API-011"]]
    x6 -.->|"BACKEND-API-011<br/>S1 Cooperative cancel"| req11a
    x7 -.->|"BACKEND-API-011<br/>S3 Cancel after finish is a no-op"| req11b
    x4 -.->|"BACKEND-API-011<br/>S4 Cancel unknown run"| req11c
```

## `stream_events` (`src/api/routes.py`)

```mermaid
flowchart TD
    z1(["GET /runs/id/events"]) --> z2{"after is a non-negative integer?"}
    z2 -- "no" --> z3(["422"])
    z2 -- "yes" --> z4["_run_or_404"]
    z4 --> z5{"run exists?"}
    z5 -- "no" --> z6(["404"])
    z5 -- "yes" --> z7{"after given?"}
    z7 -- "no" --> z8{"Last-Event-ID is digits?"}
    z8 -- "yes" --> z9["resume point = Last-Event-ID"]
    z8 -- "no (absent or not a non-negative integer)" --> z10["resume point = 0, no error"]
    z7 -- "yes" --> z11["resume point = after (takes precedence)"]
    z9 --> z12
    z10 --> z12
    z11 --> z12["stream(): subscribe first, then replay"]
    z12 --> z13["yield stored events with seq greater than resume point"]
    z13 --> z14{"run already finished?"}
    z14 -- "yes" --> z15(["close after replay"])
    z14 -- "no" --> z16["await next event from the queue"]
    z16 --> z17{"seq not greater than last sent?"}
    z17 -- "yes (duplicate of replay)" --> z16
    z17 -- "no" --> z18["yield frame, last = seq"]
    z18 --> z19{"type is run.finished?"}
    z19 -- "no" --> z16
    z19 -- "yes" --> z20(["close the stream"])
    z15 --> z21["finally: unsubscribe"]
    z20 --> z21

    req10a[["BACKEND-API-010"]]
    req10b[["BACKEND-API-010"]]
    req10c[["BACKEND-API-010"]]
    req10d[["BACKEND-API-010"]]
    req10e[["BACKEND-API-010"]]
    req21[["BACKEND-API-021"]]
    z15 -.->|"BACKEND-API-010<br/>S1 Replay of a finished run"| req10a
    z11 -.->|"BACKEND-API-010<br/>S2 Resume with after"| req10b
    z9 -.->|"BACKEND-API-010<br/>S3 Resume with Last-Event-ID"| req10c
    z10 -.->|"BACKEND-API-021<br/>S1 Non-numeric header"| req21
    z17 -.->|"BACKEND-API-010<br/>S4 Live delivery without gaps or duplicates"| req10d
    z3 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10e
    z6 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10e
```

## `make_geometry_router` / `model_glb` (`src/api/geometry_routes.py`)

Mounted by `create_app`; the kernel and the GLB writer belong to the `geometry` capability (`_export_glb` calls `export_glb`).

```mermaid
flowchart TD
    g1(["GET /projects/{id}/revisions/{n}/model.glb"]) --> g2{"store.get_project is None?"}
    g2 -->|"yes"| g3["404 project not found"]
    g2 -->|"no"| g4{"store.get_revision is None?"}
    g4 -->|"yes"| g5["404 revision not found"]
    g4 -->|"no"| g6{"kernel is None?"}
    g6 -->|"yes"| g7["503 no geometry kernel is configured"]
    g6 -->|"no"| g8["async with lock (one build at a time)"]
    g8 --> g9{"cache hit for revision.id?"}
    g9 -->|"yes"| g14["Response(glb, model/gltf-binary, Cache-Control immutable)"]
    g9 -->|"no"| g10["await to_thread(build_glb): kernel.build + export_glb"]
    g10 --> g11{"KernelUnavailable?"}
    g11 -->|"yes"| g12["503 geometry kernel unavailable"]
    g11 -->|"no"| g13["cache[revision.id] = glb; evict oldest beyond 32"]
    g13 --> g14

    r7a[["GEOMETRY-007"]]
    r7b[["GEOMETRY-007"]]
    r7c[["GEOMETRY-007"]]
    r7d[["GEOMETRY-007"]]
    r8[["GEOMETRY-008"]]
    g3 -.->|"GEOMETRY-007<br/>S2 Unknown project or revision"| r7a
    g5 -.->|"GEOMETRY-007<br/>S2 Unknown project or revision"| r7a
    g7 -.->|"GEOMETRY-007<br/>S3 No usable kernel"| r7b
    g12 -.->|"GEOMETRY-007<br/>S3 No usable kernel"| r7b
    g14 -.->|"GEOMETRY-007<br/>S1 A revision's model is returned"| r7c
    g9 -.->|"GEOMETRY-007<br/>S4 The model is generated once per revision"| r7d
    g10 -.->|"GEOMETRY-008<br/>S1 Other requests are served while the kernel is busy"| r8
```

## `latest_report` (`src/api/verification_routes.py`)

```mermaid
flowchart TD
    l1(["latest_report(store, project_id)"]) --> l2["for run in reversed(list_runs)"]
    l2 --> l3["names = step_id to name from step.started events"]
    l3 --> l4["for event in reversed(events)"]
    l4 --> l5{"step.finished, status ok and name is verify_design?"}
    l5 -->|"no"| l4
    l5 -->|"yes"| l6{"output validates as VerificationReport?"}
    l6 -->|"yes"| l7(["return report"])
    l6 -->|"ValidationError"| l4
    l4 -->|"events exhausted"| l2
    l2 -->|"runs exhausted"| l8(["return None"])

    r8a[["VERIFY-008"]]
    r8b[["VERIFY-008"]]
    l7 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| r8a
    l6 -.->|"VERIFY-008<br/>S5 Malformed or failed verification steps are ignored"| r8b
    l5 -.->|"VERIFY-008<br/>S5 Malformed or failed verification steps are ignored"| r8b
    l8 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8a
```

## `get_verification` (`src/api/verification_routes.py`)

```mermaid
flowchart TD
    v1(["GET /projects/{id}/verification"]) --> v2{"store.get_project is None?"}
    v2 -->|"yes"| v3["404 project not found"]
    v2 -->|"no"| v4["current = store.current_revision; report = latest_report"]
    v4 --> v5{"report and current both present?"}
    v5 -->|"yes"| v6["report = mark_stale(report, current.id)"]
    v5 -->|"no"| v7["report left as is"]
    v6 --> v8["answer: revision_number or null, report or null, stale"]
    v7 --> v8
    v8 --> v9(["200 JSON"])

    r8c[["VERIFY-008"]]
    v3 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8c
    v6 -.->|"VERIFY-008<br/>S3 A newer revision invalidates the stored report"| r8c
    v9 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| r8c
    v7 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8c
```

## Known gaps

- `Store` / `get_revision` and `current_revision` return `None` for an unknown project or number (`r9`); only the routes' 404 mapping is specified (BACKEND-API-005).
- `Store` / `create_run`, `add_message` and `active_run_id` do not check that the project exists; only the routes guard with 404, and BACKEND-API-023 covers just `allocate_part_id` and `create_revision`.
- `stream_events` / a `Last-Event-ID` made of non-ASCII digits is accepted by `str.isdigit()` and would fail `int()`; BACKEND-API-021 covers only an ASCII non-numeric value.
- `config` / `has_key` for provider `openai` is specified in AGENT-LOOP-021, not in BACKEND-API-004 (which names only scripted and Anthropic).
- `model_glb` / a `GeometryError` raised by `kernel.build` is not caught, so it surfaces as a 500; GEOMETRY-007.S3 maps only `KernelUnavailable` to 503.
- `model_glb` / the 32-entry cache bound (`popitem(last=False)`) has no scenario; GEOMETRY-007.S4 covers only generation once per revision.
- `get_verification` / a project with a stored report but no revision returns the report unmarked with `revision_number: null`; VERIFY-008 does not specify this case (a real run cannot produce it).
- `latest_report` / events that fail `VerificationReport` validation are skipped silently; VERIFY-008.S5 covers a failed or malformed step, not which older report wins afterwards.
