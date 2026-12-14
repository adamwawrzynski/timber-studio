# backend-api — Code Paths

Diagram of `src/domain/events.py`, `src/store/sqlite.py`, `src/api/app.py`, `src/api/manager.py`, `src/api/routes.py`,
annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class that has branching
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
    isdict -- "yes" --> lookup{"EVENT_PAYLOADS has a model for data.type?"}
    lookup -- "no" --> notyped["return data unchanged"]
    notyped --> literal["type Literal rejects the unknown type"]
    literal --> rej1(["ValidationError"])
    lookup -- "yes" --> validate["model.model_validate(payload)"]
    validate --> ok{"payload valid?"}
    ok -- "yes" --> typed(["AgentEvent with typed payload"])
    ok -- "no (missing field or bad enum)" --> rej2(["ValidationError"])

    req1S3[["BACKEND-API-001"]]
    req1S4[["BACKEND-API-001"]]
    typed -.->|"BACKEND-API-001<br/>S3 Event payload is validated per type"| req1S3
    literal -.->|"BACKEND-API-001<br/>S4 Unknown type or malformed payload is rejected"| req1S4
    rej2 -.->|"BACKEND-API-001<br/>S4 Unknown type or malformed payload is rejected"| req1S4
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
        l2 -- "yes" --> l4(["return events with seq greater than after, ordered by seq"])
    end

    subgraph revs["allocate_part_id / create_revision / get_revision / current_revision"]
        r1(["allocate_part_id"]) --> r2["read next_part_seq, store +1"]
        r2 --> r3(["return P-nnn, never reused"])
        r4(["create_revision"]) --> r5["number = MAX(number) + 1 per project; INSERT parts_json snapshot"]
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
    req3a[["BACKEND-API-003"]]
    req3b[["BACKEND-API-003"]]
    req3c[["BACKEND-API-003"]]
    req3d[["BACKEND-API-003"]]
    req6[["BACKEND-API-006"]]
    i4 -.->|"BACKEND-API-002<br/>S3 Events survive reopening the database"| req2a
    a12 -.->|"BACKEND-API-002<br/>S1 Sequence numbers are gap-free per run"| req2b
    a8 -.->|"BACKEND-API-002<br/>S4 Invalid event is not stored"| req2c
    a11 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2d
    a5 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2d
    l4 -.->|"BACKEND-API-002<br/>S2 Listing after a sequence number"| req2e
    r3 -.->|"BACKEND-API-003<br/>S4 Part ids are never reused"| req3a
    r6 -.->|"BACKEND-API-003<br/>S3 Revision numbers per project"| req3b
    r10 -.->|"BACKEND-API-003<br/>S5 Stored revisions are immutable snapshots"| req3c
    u5 -.->|"BACKEND-API-003<br/>S6 Runs are listed oldest first with their status"| req3d
    u9 -.->|"BACKEND-API-006<br/>S5 A finished run frees the project"| req6
```

## `create_app` (`src/api/app.py`)

```mermaid
flowchart TD
    c1(["create_app(db_path, settings, runner, cancel_grace_s)"]) --> c2["settings = settings or Settings()"]
    c2 --> c3["Store(db_path); RunManager(store, settings, runner, grace)"]
    c3 --> c4["manager.recover_interrupted()"]
    c4 --> c5["include_router(router, prefix /api)"]
    c5 --> c6(["FastAPI app"])

    req8[["BACKEND-API-008"]]
    c4 -.->|"BACKEND-API-008<br/>S5 Interrupted runs are closed on startup"| req8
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

## `config` (`src/api/routes.py`)

```mermaid
flowchart TD
    k1(["GET /config"]) --> k2{"provider is scripted?"}
    k2 -- "yes" --> k3(["has_key = true"])
    k2 -- "no" --> k4{"api_key set?"}
    k4 -- "yes" --> k5(["has_key = true, key itself never returned"])
    k4 -- "no" --> k6(["has_key = false"])

    req4a[["BACKEND-API-004"]]
    req4b[["BACKEND-API-004"]]
    req4c[["BACKEND-API-004"]]
    k3 -.->|"BACKEND-API-004<br/>S2 Scripted provider config"| req4a
    k6 -.->|"BACKEND-API-004<br/>S3 Anthropic without a key"| req4b
    k5 -.->|"BACKEND-API-004<br/>S4 Anthropic with a key never leaks it"| req4c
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
    t5 -- "yes" --> t7{"store.active_run_id is set?"}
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
    z8 -- "no" --> z10["resume point = 0"]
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
    z15 -.->|"BACKEND-API-010<br/>S1 Replay of a finished run"| req10a
    z11 -.->|"BACKEND-API-010<br/>S2 Resume with after"| req10b
    z9 -.->|"BACKEND-API-010<br/>S3 Resume with Last-Event-ID"| req10c
    z17 -.->|"BACKEND-API-010<br/>S4 Live delivery without gaps or duplicates"| req10d
    z3 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10e
    z6 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10e
```

## Known gaps

- `Store` / `append_event` (unknown run raises `KeyError`) has no requirement or scenario in `spec.md`.
- `Store` / `list_events` (unknown run returns an empty list) and `allocate_part_id` / `create_revision` (no check that the project exists, an unknown project fails with a raw error or stores an orphan revision) have no requirement; only the routes guard with 404.
- `RunManager` / `_run_runner` (runner task cancelled by something other than the backend's cancel flag is reported as `cancelled`) has no scenario.
- `RunManager` / `ensure_finished` (run missing: silently returns) has no requirement.
- `RunManager` / `request_cancel` (run is `running` but has no cancel flag in this process: returns False, route answers 200) has no scenario.
- `stream_events` (non-numeric `Last-Event-ID` silently treated as 0) is not specified; BACKEND-API-010 only covers a numeric header.
