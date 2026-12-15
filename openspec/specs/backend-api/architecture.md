# backend-api — Code Paths

Diagram of `src/domain/models.py`, `src/domain/events.py`, `src/store/sqlite.py`, `src/api/app.py`, `src/api/manager.py`,
`src/api/routes.py`, `src/api/geometry_routes.py`, `src/api/verification_routes.py`, `src/api/revisions_routes.py`,
`src/api/parts_routes.py`, `src/api/question_routes.py`, annotated with the requirement IDs from `spec.md` that cover each
path. One diagram per function/class that has branching logic, in source order (the API modules follow the order in which
`create_app` mounts them). Left out as pass-through or data-only: `src/domain/models.py` `RevisionSummary`, `Revision`,
`Project` and `Message` (plain pydantic models), `src/api/runs.py` (`Settings`, `RunContext`, `ProjectHandle`, `AgentRunner`
types), `_Handle` in `manager.py` (delegates to `Store`; `commit_revision` binds the run id, BACKEND-API-007), and the route
functions `health` (BACKEND-API-004.S1), `list_projects` (BACKEND-API-030, the branching is in `Store.list_projects`),
`create_project` (blank name rejected by `NonBlank` -> 422, BACKEND-API-005.S2), `get_project` (BACKEND-API-005.S3;
`current_revision` is `None` or the highest revision), `list_messages`, `list_revisions`, `list_runs` and `get_run` (all
only call `_project_or_404` / `_run_or_404` and the store; BACKEND-API-005.S6, 005.S5, 012.S1/S2, 009.S1-S3).

## `Joint` (`src/domain/models.py`)

```mermaid
flowchart TD
    j1(["Joint built from data"]) --> j2{"kind in tenon, dowel, screw; role in tenon, mortise, hole; axis in x, y, z?"}
    j2 -- "no" --> j3(["ValidationError"])
    j2 -- "yes" --> j4{"position_mm has exactly 3 numbers?"}
    j4 -- "no" --> j3
    j4 -- "yes" --> j5{"width_mm and length_mm greater than 0; thickness_mm None or greater than 0?"}
    j5 -- "no (for example width_mm 0)" --> j6(["ValidationError"])
    j5 -- "yes" --> j7(["Joint accepted; thickness_mm None means tenon thickness = width"])

    req1a[["BACKEND-API-001"]]
    j7 -.->|"BACKEND-API-001<br/>S5 Kinds, taper and joints validate"| req1a
    j6 -.->|"BACKEND-API-001<br/>S5 Kinds, taper and joints validate (joint with width_mm 0)"| req1a
```

## `Part` (`src/domain/models.py`)

```mermaid
flowchart TD
    p1(["Part built from data"]) --> p2{"kind in box, cylinder, tapered_leg?"}
    p2 -- "no" --> p3(["ValidationError"])
    p2 -- "yes" --> p4{"size_mm, position_mm, rotation_deg are 3 numbers; color matches #rrggbb?"}
    p4 -- "no" --> p3
    p4 -- "yes" --> p5{"_positive: every size_mm component greater than 0?"}
    p5 -- "no" --> p3
    p5 -- "yes" --> p6{"taper_ratio between 0.1 and 1; every joint a valid Joint?"}
    p6 -- "no (for example taper_ratio 0.05)" --> p3
    p6 -- "yes" --> p7{"_kind_rules: kind is cylinder and size_mm x differs from z?"}
    p7 -- "yes" --> p3
    p7 -- "no" --> p8{"_kind_rules: taper_ratio not 1 and kind is not tapered_leg?"}
    p8 -- "yes" --> p3
    p8 -- "no" --> p9["defaults applied: rotation_deg [0, 0, 0], taper_ratio 1, joints empty, locked false"]
    p9 --> p10(["Part accepted"])

    req1a[["BACKEND-API-001"]]
    req44[["BACKEND-API-044"]]
    p10 -.->|"BACKEND-API-001<br/>S1 Valid part is accepted with defaults"| req1a
    p3 -.->|"BACKEND-API-001<br/>S2 Invalid part is rejected"| req1a
    p3 -.->|"BACKEND-API-001<br/>S5 Kinds, taper and joints validate"| req1a
    p9 -.->|"BACKEND-API-044<br/>S1 Old rows default to unlocked, new rows keep the flag"| req44
```

## `AgentEvent._typed_payload` (`src/domain/events.py`)

```mermaid
flowchart TD
    start(["AgentEvent built from data"]) --> isdict{"data is a dict whose payload is a dict?"}
    isdict -- "no" --> passthrough["return data unchanged (payload must already be a model)"]
    isdict -- "yes" --> lookup{"EVENT_PAYLOADS has a model for data.type? (8 types incl. decision.recorded)"}
    lookup -- "no" --> notyped["return data unchanged"]
    notyped --> literal["type Literal rejects the unknown type"]
    literal --> rej1(["ValidationError"])
    lookup -- "yes" --> validate["model.model_validate(payload), extra fields forbidden; new fields decision_id / revision_id default to None, phase must be one of the 7 names or null"]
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

    subgraph projects["create_project / get_project / list_projects / add_message / list_messages"]
        pr1(["create_project"]) --> pr2["INSERT projects with next_part_seq 1"]
        pr2 --> pr3(["return Project with opaque id and created_at"])
        pr4(["get_project"]) --> pr5{"row found?"}
        pr5 -- "no" --> pr6(["return None"])
        pr5 -- "yes" --> pr7(["return Project"])
        pr8(["list_projects"]) --> pr9{"any project rows?"}
        pr9 -- "no" --> pr10(["return empty list"])
        pr9 -- "yes" --> pr11["counts of messages and revisions; updated_at = MAX of created_at over project, messages, revisions, runs (COALESCE to project created_at)"]
        pr11 --> pr12(["ordered by updated_at descending, then rowid descending"])
        pr13(["add_message / list_messages"]) --> pr14(["INSERT with optional run_id; list ordered by rowid"])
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

    subgraph revs["allocate_part_id / create_revision / get_revision / current_revision / list_revisions"]
        r1(["allocate_part_id"]) --> r1a{"project row exists?"}
        r1a -- "no" --> r1b(["raise KeyError(project_id), no row changed"])
        r1a -- "yes" --> r2["read next_part_seq, store +1"]
        r2 --> r3(["return P-nnn, never reused"])
        r4(["create_revision(project_id, run_id, summary, parts)"]) --> r4a{"project exists?"}
        r4a -- "no" --> r4b(["raise KeyError(project_id), no revision stored"])
        r4a -- "yes" --> r5["number = MAX(number) + 1 per project; INSERT parts_json = each part model_dump() (includes locked and joints)"]
        r5 --> r6(["return Revision; run_id None for restore and lock"])
        r7(["get_revision / current_revision"]) --> r8{"row found?"}
        r8 -- "no" --> r9(["return None"])
        r8 -- "yes" --> r10["json.loads(parts_json) then Part(**part): a missing locked key takes the default false"]
        r10 --> r11(["Revision rebuilt from the stored snapshot"])
        r12(["list_revisions"]) --> r13(["summaries ordered by number, parts_count from json_array_length"])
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
    req3[["BACKEND-API-003"]]
    req100c[["BACKEND-API-100"]]
    req6[["BACKEND-API-006"]]
    req20[["BACKEND-API-020"]]
    req23[["BACKEND-API-023"]]
    req30[["BACKEND-API-030"]]
    req44[["BACKEND-API-044"]]
    i4 -.->|"BACKEND-API-002<br/>S3 Events survive reopening the database"| req2a
    a12 -.->|"BACKEND-API-002<br/>S1 Sequence numbers are gap-free per run"| req2a
    a8 -.->|"BACKEND-API-002<br/>S4 Invalid event is not stored"| req2a
    a11 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2a
    a5 -.->|"BACKEND-API-002<br/>S5 run.finished closes the run"| req2a
    l4 -.->|"BACKEND-API-002<br/>S2 Listing after a sequence number"| req2a
    pr3 -.->|"BACKEND-API-003<br/>S1 Project round trip"| req3
    pr6 -.->|"BACKEND-API-003<br/>S1 Project round trip"| req3
    pr14 -.->|"BACKEND-API-003<br/>S2 Messages are listed oldest first"| req3
    r3 -.->|"BACKEND-API-003<br/>S4 Part ids are never reused"| req3
    r6 -.->|"BACKEND-API-003<br/>S3 Revision numbers per project"| req3
    r11 -.->|"BACKEND-API-003<br/>S5 Stored revisions are immutable snapshots"| req3
    u5 -.->|"BACKEND-API-003<br/>S6 Runs are listed oldest first with their status"| req3
    l4 -.->|"BACKEND-API-100<br/>S3 Decision events replay in order"| req100c
    u9 -.->|"BACKEND-API-006<br/>S5 A finished run frees the project"| req6
    a3 -.->|"BACKEND-API-020<br/>S1 Append to an unknown run"| req20
    l3 -.->|"BACKEND-API-020<br/>S2 List events of an unknown run"| req20
    r1b -.->|"BACKEND-API-023<br/>S2 Part id for an unknown project"| req23
    r4b -.->|"BACKEND-API-023<br/>S1 Revision for an unknown project"| req23
    pr10 -.->|"BACKEND-API-030<br/>S1 Empty database"| req30
    pr11 -.->|"BACKEND-API-030<br/>S4 An empty project reports its creation time"| req30
    pr12 -.->|"BACKEND-API-030<br/>S3 Newest activity first"| req30
    r5 -.->|"BACKEND-API-044<br/>S1 Old rows default to unlocked, new rows keep the flag"| req44
    r10 -.->|"BACKEND-API-044<br/>S1 Old rows default to unlocked, new rows keep the flag"| req44
```

## `create_app` (`src/api/app.py`)

```mermaid
flowchart TD
    c1(["create_app(db_path, settings, runner, cancel_grace_s, kernel, store, reference_resolver, reference_transport, questions)"]) --> c2["settings = settings or Settings()"]
    c2 --> c3["store = store or Store(db_path); RunManager(store, settings, runner, grace)"]
    c3 --> c4["manager.recover_interrupted()"]
    c4 --> c5["include_router(router, prefix /api)"]
    c5 --> c6["include_router(make_geometry_router(store, kernel), prefix /api)"]
    c6 --> c7["include_router(make_verification_router(store), prefix /api)"]
    c7 --> c8["include_router(make_revisions_router(store), prefix /api)"]
    c8 --> c9["include_router(make_parts_router(store), prefix /api)"]
    c9 --> c9b["include_router(requirements, settings and references routers, prefix /api)"]
    c9b --> c10{"questions broker given?"}
    c10 -- "yes" --> c11["include_router(make_question_router(store, questions), prefix /api)"]
    c10 -- "no" --> c12["answer endpoint not mounted"]
    c11 --> c13(["FastAPI app"])
    c12 --> c13

    req8[["BACKEND-API-008"]]
    req40[["BACKEND-API-040"]]
    req43[["BACKEND-API-043"]]
    req45[["BACKEND-API-045"]]
    reqg[["GEOMETRY-007"]]
    reqv[["VERIFY-008"]]
    c4 -.->|"BACKEND-API-008<br/>S5 Interrupted runs are closed on startup"| req8
    c6 -.->|"GEOMETRY-007<br/>S3 No usable kernel (kernel=None is mounted, answers 503)"| reqg
    c7 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| reqv
    c8 -.->|"BACKEND-API-040<br/>S1 Restore appends a copy and leaves the original untouched"| req40
    c9 -.->|"BACKEND-API-043<br/>S1 Locking creates a revision with the flag set"| req43
    c11 -.->|"BACKEND-API-045<br/>S1 The answer reaches the waiting question"| req45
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
        f5 --> f6["emit run.finished with status, error and usage totals (tool_calls = number of step.started)"]
        f6 --> f7(["exactly one run.finished"])
        f8(["recover_interrupted"]) --> f9["for each run still running: ensure_finished(failed, interrupted by a server restart)"]
    end

    req6[["BACKEND-API-006"]]
    req7[["BACKEND-API-007"]]
    req8[["BACKEND-API-008"]]
    req11[["BACKEND-API-011"]]
    req22[["BACKEND-API-022"]]
    s5 -.->|"BACKEND-API-007<br/>S1 run.started comes first"| req7
    e8 -.->|"BACKEND-API-007<br/>S2 Persisted before published"| req7
    e6 -.->|"BACKEND-API-007<br/>S3 Assistant message is stored in the chat"| req7
    e4 -.->|"BACKEND-API-007<br/>S4 Invalid emitted event does not break the run"| req7
    s2 -.->|"BACKEND-API-006<br/>S1 Run is accepted and the message stored first"| req6
    s2 -.->|"BACKEND-API-006<br/>S6 The stored user message carries the run id"| req6
    v7 -.->|"BACKEND-API-008<br/>S1 Runner raises"| req8
    w12 -.->|"BACKEND-API-008<br/>S2 Runner returns without finishing"| req8
    f5 -.->|"BACKEND-API-008<br/>S3 Open steps are closed"| req8
    v3 -.->|"BACKEND-API-008<br/>S4 No runner configured"| req8
    f9 -.->|"BACKEND-API-008<br/>S5 Interrupted runs are closed on startup"| req8
    f3 -.->|"BACKEND-API-008<br/>S6 Runner raises after finishing"| req8
    q5 -.->|"BACKEND-API-011<br/>S1 Cooperative cancel"| req11
    w7 -.->|"BACKEND-API-011<br/>S2 Unresponsive runner is cancelled by the backend"| req11
    f3 -.->|"BACKEND-API-011<br/>S5 Runner finishes itself during forced cancel"| req11
    q3 -.->|"BACKEND-API-011<br/>S3 Cancel after finish is a no-op"| req11
    q3 -.->|"BACKEND-API-022<br/>S1 Running in the database but not in this process"| req22
    w9 -.->|"BACKEND-API-022<br/>S2 Runner cancelled from outside"| req22
    f3 -.->|"BACKEND-API-022<br/>S3 ensure_finished on an unknown run"| req22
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

    req4[["BACKEND-API-004"]]
    req21k[["AGENT-LOOP-021"]]
    k3 -.->|"BACKEND-API-004<br/>S2 Scripted provider config"| req4
    k6 -.->|"BACKEND-API-004<br/>S3 Anthropic without a key"| req4
    k5 -.->|"BACKEND-API-004<br/>S4 Anthropic with a key never leaks it"| req4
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
    g5 -- "yes" --> g7(["full Revision with parts, each part with its locked flag"])

    req5[["BACKEND-API-005"]]
    req44[["BACKEND-API-044"]]
    g4 -.->|"BACKEND-API-005<br/>S4 Unknown project returns 404"| req5
    g6 -.->|"BACKEND-API-005<br/>S5 Revision listing and fetch"| req5
    g7 -.->|"BACKEND-API-005<br/>S5 Revision listing and fetch"| req5
    g7 -.->|"BACKEND-API-044<br/>S1 Old rows default to unlocked, new rows keep the flag"| req44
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

    req6[["BACKEND-API-006"]]
    t10 -.->|"BACKEND-API-006<br/>S1 Run is accepted and the message stored first"| req6
    t10 -.->|"BACKEND-API-006<br/>S6 The stored user message carries the run id"| req6
    t6 -.->|"BACKEND-API-006<br/>S2 Unknown project"| req6
    t3 -.->|"BACKEND-API-006<br/>S3 Blank message is rejected"| req6
    t8 -.->|"BACKEND-API-006<br/>S4 Second concurrent run is refused"| req6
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

    req11[["BACKEND-API-011"]]
    x6 -.->|"BACKEND-API-011<br/>S1 Cooperative cancel"| req11
    x7 -.->|"BACKEND-API-011<br/>S3 Cancel after finish is a no-op"| req11
    x4 -.->|"BACKEND-API-011<br/>S4 Cancel unknown run"| req11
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

    req10[["BACKEND-API-010"]]
    req21[["BACKEND-API-021"]]
    z15 -.->|"BACKEND-API-010<br/>S1 Replay of a finished run"| req10
    z11 -.->|"BACKEND-API-010<br/>S2 Resume with after"| req10
    z9 -.->|"BACKEND-API-010<br/>S3 Resume with Last-Event-ID"| req10
    z17 -.->|"BACKEND-API-010<br/>S4 Live delivery without gaps or duplicates"| req10
    z3 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10
    z6 -.->|"BACKEND-API-010<br/>S5 Unknown run and invalid after"| req10
    z10 -.->|"BACKEND-API-021<br/>S1 Non-numeric header"| req21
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

    r7[["GEOMETRY-007"]]
    r8[["GEOMETRY-008"]]
    g3 -.->|"GEOMETRY-007<br/>S2 Unknown project or revision"| r7
    g5 -.->|"GEOMETRY-007<br/>S2 Unknown project or revision"| r7
    g7 -.->|"GEOMETRY-007<br/>S3 No usable kernel"| r7
    g12 -.->|"GEOMETRY-007<br/>S3 No usable kernel"| r7
    g14 -.->|"GEOMETRY-007<br/>S1 A revision's model is returned"| r7
    g9 -.->|"GEOMETRY-007<br/>S4 The model is generated once per revision"| r7
    g10 -.->|"GEOMETRY-008<br/>S1 Other requests are served while the kernel is busy"| r8
```

## `latest_report` (`src/api/verification_routes.py`)

```mermaid
flowchart TD
    l1(["latest_report(store, project_id, revision_id=None)"]) --> l2["for run in reversed(list_runs)"]
    l2 --> l3["names = step_id to name from step.started events"]
    l3 --> l4["for event in reversed(events)"]
    l4 --> l5{"step.finished, status ok and name is verify_design?"}
    l5 -->|"no"| l4
    l5 -->|"yes"| l6{"output validates as VerificationReport?"}
    l6 -->|"ValidationError"| l4
    l6 -->|"yes"| l9{"revision_id is None or report.revision_id equals it?"}
    l9 -->|"yes"| l7(["return report"])
    l9 -->|"no"| l4
    l4 -->|"events exhausted"| l2
    l2 -->|"runs exhausted"| l8(["return None"])

    r8[["VERIFY-008"]]
    r12[["VERIFY-012"]]
    l7 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| r8
    l6 -.->|"VERIFY-008<br/>S5 Malformed or failed verification steps are ignored"| r8
    l5 -.->|"VERIFY-008<br/>S5 Malformed or failed verification steps are ignored"| r8
    l8 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8
    l9 -.->|"VERIFY-012<br/>S1 An older revision keeps its own report"| r12
    l8 -.->|"VERIFY-012<br/>S2 A revision that was never verified has no report"| r12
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

    r8[["VERIFY-008"]]
    v3 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8
    v6 -.->|"VERIFY-008<br/>S3 A newer revision invalidates the stored report"| r8
    v9 -.->|"VERIFY-008<br/>S2 The endpoint returns the report of the current revision"| r8
    v7 -.->|"VERIFY-008<br/>S4 No report and unknown project"| r8
```

## `get_revision_verification` (`src/api/verification_routes.py`)

```mermaid
flowchart TD
    w1(["GET /projects/{id}/revisions/{n}/verification"]) --> w2{"store.get_project is None?"}
    w2 -->|"yes"| w3(["404 project not found"])
    w2 -->|"no"| w4{"store.get_revision is None?"}
    w4 -->|"yes"| w5(["404 revision not found"])
    w4 -->|"no"| w6["report = latest_report(store, project_id, revision.id)"]
    w6 --> w7(["200: revision_number n, report or null, stale always false"])

    r12[["VERIFY-012"]]
    w3 -.->|"VERIFY-012<br/>S3 Unknown targets are 404"| r12
    w5 -.->|"VERIFY-012<br/>S3 Unknown targets are 404"| r12
    w7 -.->|"VERIFY-012<br/>S1 An older revision keeps its own report"| r12
    w7 -.->|"VERIFY-012<br/>S2 A revision that was never verified has no report"| r12
```

## `restore` (`src/api/revisions_routes.py`, with `revision_or_404`)

```mermaid
flowchart TD
    s1(["POST /projects/{id}/revisions/{n}/restore"]) --> s2{"store.get_project is None?"}
    s2 -- "yes" --> s3(["404 project not found, nothing created"])
    s2 -- "no" --> s4{"store.get_revision(n) is None?"}
    s4 -- "yes" --> s5(["404 revision not found, nothing created"])
    s4 -- "no" --> s6{"store.active_run_id is set?"}
    s6 -- "yes" --> s7(["409 a run is already active, nothing created"])
    s6 -- "no" --> s8["store.create_revision(project_id, run_id None, 'Restored from Rev.NN', source.parts)"]
    s8 --> s9(["201 with the new revision; revision n and all others untouched, nothing deleted"])

    req40[["BACKEND-API-040"]]
    s9 -.->|"BACKEND-API-040<br/>S1 Restore appends a copy and leaves the original untouched"| req40
    s9 -.->|"BACKEND-API-040<br/>S2 Restore never deletes"| req40
    s3 -.->|"BACKEND-API-040<br/>S3 Unknown targets and an active run create nothing"| req40
    s5 -.->|"BACKEND-API-040<br/>S3 Unknown targets and an active run create nothing"| req40
    s7 -.->|"BACKEND-API-040<br/>S3 Unknown targets and an active run create nothing"| req40
```

## `diff` and `_changed` (`src/api/revisions_routes.py`)

```mermaid
flowchart TD
    d1(["GET /projects/{id}/revisions/{a}/diff/{b}"]) --> d2{"revision_or_404(a) found (project and revision)?"}
    d2 -- "no" --> d3(["404"])
    d2 -- "yes" --> d4{"revision_or_404(b) found?"}
    d4 -- "no" --> d3
    d4 -- "yes" --> d5["before = parts of a by id; after = parts of b by id"]
    d5 --> d6["added = sorted(after ids minus before ids); removed = sorted(before ids minus after ids)"]
    d6 --> d7["for each id in both, sorted: part differs?"]
    d7 -- "no (equal)" --> d8["not listed"]
    d7 -- "yes" --> d9["modified entry {part_id, fields = _changed: sorted names of Part fields whose model_dump value differs}"]
    d8 --> d10(["200 {from, to, added, removed, modified, requirements_preserved: null}"])
    d9 --> d10

    req41[["BACKEND-API-041"]]
    d10 -.->|"BACKEND-API-041<br/>S1 Added, removed and modified parts"| req41
    d10 -.->|"BACKEND-API-041<br/>S2 The diff is symmetric in added and removed (a equals b gives empty lists)"| req41
    d3 -.->|"BACKEND-API-041<br/>S3 Unknown targets are 404"| req41
```

## `lock_part` (`src/api/parts_routes.py`)

```mermaid
flowchart TD
    m1(["POST /projects/{id}/parts/{part_id}/lock with locked bool"]) --> m2{"store.get_project is None?"}
    m2 -- "yes" --> m3(["404 project not found"])
    m2 -- "no" --> m4["current = store.current_revision; part = the part with that id in current, else None"]
    m4 --> m5{"current is None or part is None?"}
    m5 -- "yes" --> m6(["404 part not found"])
    m5 -- "no" --> m7{"store.active_run_id is set?"}
    m7 -- "yes" --> m8(["409 a run is already active"])
    m7 -- "no" --> m9{"part.locked equals body.locked?"}
    m9 -- "yes" --> m10(["200 the current revision, nothing created"])
    m9 -- "no" --> m11["parts = current parts with locked set on that part; summary 'Lock P-nnn' or 'Unlock P-nnn'"]
    m11 --> m12["store.create_revision(project_id, run_id None, summary, parts)"]
    m12 --> m13(["200 with the new revision"])

    req43[["BACKEND-API-043"]]
    m13 -.->|"BACKEND-API-043<br/>S1 Locking creates a revision with the flag set"| req43
    m10 -.->|"BACKEND-API-043<br/>S2 Asking for the current state changes nothing"| req43
    m3 -.->|"BACKEND-API-043<br/>S3 Unknown targets and an active run"| req43
    m6 -.->|"BACKEND-API-043<br/>S3 Unknown targets and an active run"| req43
    m8 -.->|"BACKEND-API-043<br/>S3 Unknown targets and an active run"| req43
```

## `answer` (`src/api/question_routes.py`)

Mounted only when `create_app` received a question broker (see `create_app`); `QuestionBroker.answer` belongs to the `agent-loop` capability.

```mermaid
flowchart TD
    n1(["POST /runs/{run_id}/answer"]) --> n2{"body.answer non-blank after strip, at most 2000 chars (Answer)?"}
    n2 -- "no" --> n3(["422"])
    n2 -- "yes" --> n4{"store.get_run is None?"}
    n4 -- "yes" --> n5(["404 run not found"])
    n4 -- "no" --> n6{"broker.answer(run_id, text) delivered to a waiting question?"}
    n6 -- "no (nothing waits, or already answered)" --> n7(["409 the run is not waiting for an answer"])
    n6 -- "yes" --> n8(["202, the waiting ask_user call returns the text"])

    req45[["BACKEND-API-045"]]
    n8 -.->|"BACKEND-API-045<br/>S1 The answer reaches the waiting question"| req45
    n7 -.->|"BACKEND-API-045<br/>S2 Nothing waits, unknown run, bad body"| req45
    n5 -.->|"BACKEND-API-045<br/>S2 Nothing waits, unknown run, bad body"| req45
    n3 -.->|"BACKEND-API-045<br/>S2 Nothing waits, unknown run, bad body"| req45
```

## Known gaps

- `Joint` / `kind`, `role` and `axis` outside their literals, a non-3-number `position_mm`, and a non-positive `length_mm` or `thickness_mm` are rejected, but BACKEND-API-001.S5 covers only `width_mm 0`.
- `Part` / `joints[].with_part` is never checked against another part, and the matching joint on the other part is not required; BACKEND-API-001 specifies the `Joint` shape only.
- `Part` / `rotation_deg` and `position_mm` must be 3 numbers (`Vec3`); BACKEND-API-001 names the rule but no scenario rejects a wrong length for them (S2 names `size_mm` only).
- `Store` / `get_revision` and `current_revision` return `None` for an unknown project or number (`r9`); only the routes' 404 mapping is specified (BACKEND-API-005).
- `Store` / `create_run`, `add_message` and `active_run_id` do not check that the project exists; only the routes guard with 404, and BACKEND-API-023 covers just `allocate_part_id` and `create_revision`.
- `Store` / `create_revision` stores whatever `parts` it is given (no check that ids were allocated or that locked parts are unchanged); the lock rule for agents lives in AGENT-LOOP-070, not here.
- `create_app` / without a question broker `POST /runs/{id}/answer` is not mounted and answers FastAPI's generic 404; BACKEND-API-045 says it "exists only when" a broker is composed but has no scenario for the absent case.
- `answer` / a known run id whose run already finished is answered 409 like any run not waiting; the 422 check runs before the 404 (an unknown run with a blank body answers 422).
- `lock_part` / the part lookup runs before the active-run check, so an unknown part in a project with a running run answers 404, not 409; BACKEND-API-043.S3 lists the cases separately and does not fix the precedence.
- `restore` / `diff` / a non-integer `{n}`, `{a}` or `{b}` yields FastAPI's 422; BACKEND-API-040 and 041 list only 404 and 409. `diff` also reports `locked` and `joints` among `fields`, which the spec does not mention explicitly.
- `restore` / the new revision shares the source's part ids and `locked` flags and does not allocate ids; not specified beyond "a copy of revision n's parts".
- `stream_events` / a `Last-Event-ID` made of non-ASCII digits is accepted by `str.isdigit()` and would fail `int()`; BACKEND-API-021 covers only an ASCII non-numeric value.
- `config` / `has_key` for provider `openai` is specified in AGENT-LOOP-021, not in BACKEND-API-004 (which names only scripted and Anthropic).
- `model_glb` / a `GeometryError` raised by `kernel.build` is not caught, so it surfaces as a 500; GEOMETRY-007.S3 maps only `KernelUnavailable` to 503.
- `model_glb` / the 32-entry cache bound (`popitem(last=False)`) has no scenario; GEOMETRY-007.S4 covers only generation once per revision.
- `get_verification` / a project with a stored report but no revision returns the report unmarked with `revision_number: null`; VERIFY-008 does not specify this case (a real run cannot produce it).
- `latest_report` / events that fail `VerificationReport` validation are skipped silently; VERIFY-008.S5 covers a failed or malformed step, not which older report wins afterwards.
