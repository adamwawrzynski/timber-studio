# verification — Code Paths

Diagram of `src/verify/models.py`, `src/verify/checks.py`, `src/verify/engine.py`, `src/verify/gate.py`,
`src/verify/tool.py` and `src/api/verification_routes.py`, annotated with the requirement IDs from `spec.md`
that cover each path. One diagram per function/class.

Not diagrammed (no branching logic): the pydantic models and enums in `models.py` (`CheckStatus`, `Verdict`, `CheckResult`,
`VerificationReport`, `VerifyConfig`; covered by VERIFY-001), the small constructors `result`, `not_evaluated`, `placeholders`
and `_blocked`, `default_verify` (a lazy import of `verify_revision`) and the `CompletionGate`/`GateOutcome` port in
`src/agent/ports.py`. The loop side of the gate (the check step, repair feedback and bounded rounds, VERIFY-010.S1 to S8)
is `run_agent` / `run_gate` in `openspec/specs/agent-loop/architecture.md`; the wiring of kernel, gate and demo
(VERIFY-011) is `create_default_app` and `ScriptedProvider` there.

## `decide`

Pure verdict rule over the required checks.

```mermaid
flowchart TD
    S(["decide(checks)"]) --> A["required = checks with required true"]
    A --> B{"any required check is FAIL ?"}
    B -- yes --> R["return REPAIR"]
    B -- no --> C{"no required check, or any required INCONCLUSIVE, NOT_EVALUATED or STALE ?"}
    C -- yes --> I["return INCONCLUSIVE"]
    C -- no --> P["return PASS"]

    P -.->|"VERIFY-002<br/>Scenario: Warnings and non-required checks do not block a pass"| R002[["VERIFY-002"]]
    R -.->|"VERIFY-002<br/>Scenario: A failing required check demands repair, even next to an inconclusive one"| R002
    I -.->|"VERIFY-002<br/>Scenario: An inconclusive required check without failures is inconclusive"| R002
    I -.->|"VERIFY-002<br/>Scenario: Nothing verified is not a pass"| R002
```

## `summarize`

One-line report summary.

```mermaid
flowchart TD
    S(["summarize(verdict, checks)"]) --> A{"verdict is PASS ?"}
    A -- yes --> B["PASS - n of n required checks passed, plus k not evaluated when k > 0"]
    A -- no --> C{"no required check ?"}
    C -- yes --> D["INCONCLUSIVE - no required check was evaluated"]
    C -- no --> E["blocking = FAIL checks, else unsettled checks"]
    E --> F["VERDICT - first blocking check_id: message, plus (+n more issues) when more remain"]
```

## `mark_stale`

Pure staleness transform.

```mermaid
flowchart TD
    S(["mark_stale(report, current_revision_id)"]) --> A{"report.revision_id == current_revision_id ?"}
    A -- yes --> B["return the same report object"]
    A -- no --> C["return a copy: stale true, verdict INCONCLUSIVE, summary names the old revision, every check STALE"]

    B -.->|"VERIFY-008<br/>Scenario: mark_stale is pure and idempotent on current reports"| R008[["VERIFY-008"]]
    C -.->|"VERIFY-008<br/>Scenario: A newer revision invalidates the stored report"| R008
```

## `schema_validity`

Re-validates stored parts.

```mermaid
flowchart TD
    S(["schema_validity(parts)"]) --> A{"parts empty ?"}
    A -- yes --> X1["FAIL the design has no parts"]
    A -- no --> B["per part: Part.model_validate(model_dump()), track duplicate ids"]
    B --> C{"any invalid or duplicate id ?"}
    C -- no --> P["PASS n parts are well-formed"]
    C -- yes --> X2["FAIL invalid and duplicate ids, part_ids lists them"]

    P -.->|"VERIFY-003<br/>Scenario: A well-formed design passes both checks"| R003[["VERIFY-003"]]
    X1 -.->|"VERIFY-003<br/>Scenario: An empty design fails and blocks the kernel checks"| R003
    X2 -.->|"VERIFY-003<br/>Scenario: Invalid or duplicate parts fail schema validity by id"| R003
```

## `geometry_validity`

```mermaid
flowchart TD
    S(["geometry_validity(model, parts)"]) --> A["for each part: model.measure(part.id)"]
    A -- "GeometryError" --> X1["FAIL part could not be measured, part_ids is that part"]
    A --> B{"any solid invalid or volume <= 0 ?"}
    B -- yes --> X2["FAIL invalid solids, listed by id"]
    B -- no --> P["PASS every part is a valid solid"]

    P -.->|"VERIFY-003<br/>Scenario: A well-formed design passes both checks"| R003[["VERIFY-003"]]
    X1 -.->|"VERIFY-003<br/>Scenario: A kernel GeometryError is a geometry failure naming the part"| R003
```

## `part_interference`

```mermaid
flowchart TD
    S(["part_interference(model, parts, cfg)"]) --> A["for every pair: volume = model.common_volume_mm3(a, b)"]
    A --> B{"volume > interference_tolerance_mm3 ?"}
    B -- yes --> C["record pair a, b and volume"]
    B -- no --> D["pair ignored, so touching and sub-tolerance overlap pass"]
    C --> E{"any pair recorded ?"}
    D --> E
    E -- no --> P["PASS no forbidden overlap"]
    E -- yes --> F["FAIL first pair and volume in the message, part_ids of all involved parts, details.pairs"]

    P -.->|"VERIFY-004<br/>Scenario: Face contact is allowed"| R004[["VERIFY-004"]]
    D -.->|"VERIFY-004<br/>Scenario: Overlap below the tolerance is ignored"| R004
    F -.->|"VERIFY-004<br/>Scenario: Overlapping parts fail with the pair and the volume"| R004
```

## `connectivity`

Union-find over parts whose distance is within the contact tolerance.

```mermaid
flowchart TD
    S(["connectivity(model, parts, cfg)"]) --> A["every part is its own root"]
    A --> B["for every pair: model.distance_mm(a, b) <= contact_tolerance_mm ?"]
    B -- yes --> C["union the two roots"]
    B -- no --> D["leave apart"]
    C --> E["group parts by root, largest component first"]
    D --> E
    E --> F{"exactly one component ?"}
    F -- yes --> P["PASS all parts are connected"]
    F -- no --> X["FAIL floating parts: every part outside the largest component, details.components"]

    P -.->|"VERIFY-005<br/>Scenario: A touching chain is connected"| R005[["VERIFY-005"]]
    X -.->|"VERIFY-005<br/>Scenario: A floating part is reported"| R005
    B -.->|"VERIFY-005<br/>Scenario: The contact tolerance is inclusive"| R005
```

## `contained`

Runs one check; a crash becomes an `INCONCLUSIVE` result.

```mermaid
flowchart TD
    S(["contained(check_id, run, unavailable)"]) --> A["return run()"]
    A -- "the unavailable exception type (KernelUnavailable)" --> X1["INCONCLUSIVE geometry kernel unavailable"]
    A -- "any other Exception" --> X2["INCONCLUSIVE with the exception class name only, never its text"]

    X1 -.->|"VERIFY-007<br/>Scenario: An unavailable kernel yields an inconclusive verdict"| R007[["VERIFY-007"]]
    X2 -.->|"VERIFY-007<br/>Scenario: A crashing check is contained and does not leak its message"| R007
```

## `_kernel_checks`

Runs the three model-dependent checks in order, each inside `contained`.

```mermaid
flowchart TD
    S(["_kernel_checks(revision, model, cfg)"]) --> A["next of geometry_validity, part_interference, connectivity"]
    A --> B["out.append(contained(check_id, run, KernelUnavailable))"]
    B --> C{"out[0] is FAIL ?"}
    C -- yes --> D["return out plus NOT_EVALUATED blocked by geometry_validity for the checks not yet run"]
    C -- no --> E{"more checks ?"}
    E -- yes --> A
    E -- no --> F["return the three results"]

    D -.->|"VERIFY-003<br/>Scenario: A kernel GeometryError is a geometry failure naming the part (later checks NOT_EVALUATED)"| R003[["VERIFY-003"]]
    B -.->|"VERIFY-007<br/>Scenario: A crashing check is contained and does not leak its message"| R007[["VERIFY-007"]]
```

## `verify_revision`

Synchronous, deterministic engine; imports no agent, LLM or network code.

```mermaid
flowchart TD
    S(["verify_revision(revision, kernel, config)"]) --> A["schema = schema_validity(parts)"]
    A --> B{"schema is FAIL ?"}
    B -- yes --> C["kernel checks NOT_EVALUATED, blocked by schema_validity"]
    B -- no --> D["model = kernel.build(parts), then _kernel_checks"]
    D -- "GeometryError" --> E["geometry_validity FAIL naming the part, the other two NOT_EVALUATED"]
    D -- "KernelUnavailable" --> F["the three kernel checks INCONCLUSIVE geometry kernel unavailable"]
    D -- "any other Exception" --> G["the three kernel checks INCONCLUSIVE with the exception class name"]
    C --> H["checks = schema, kernel checks, three NOT_EVALUATED placeholders"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["verdict = decide(checks), summary = summarize(...)"]
    I --> J["return VerificationReport bound to revision id and number"]

    C -.->|"VERIFY-003<br/>Scenario: An empty design fails and blocks the kernel checks"| R003[["VERIFY-003"]]
    E -.->|"VERIFY-003<br/>Scenario: A kernel GeometryError is a geometry failure naming the part"| R003
    F -.->|"VERIFY-007<br/>Scenario: An unavailable kernel yields an inconclusive verdict"| R007[["VERIFY-007"]]
    H -.->|"VERIFY-006<br/>Scenario: Unevaluated areas are visible"| R006[["VERIFY-006"]]
    J -.->|"VERIFY-007<br/>Scenario: Same input, same report, no agent code involved"| R007
    J -.->|"VERIFY-001<br/>Scenario: A report round-trips through JSON"| R001[["VERIFY-001"]]
```

## `feedback_for`

```mermaid
flowchart TD
    S(["feedback_for(report)"]) --> A["keep required checks that are FAIL or INCONCLUSIVE"]
    A --> B["one line each: check_id: status - message"]
    B --> C["return the lines joined by newlines, empty when none"]

    B -.->|"VERIFY-010<br/>Scenario: The real gate builds feedback from failing checks"| R010[["VERIFY-010"]]
```

## `VerificationGate`

Class: the harness-side completion gate; `check` runs the engine in a worker thread.

```mermaid
flowchart TD
    S(["check(project)"]) --> A["revision = project.current_revision()"]
    A --> B{"revision is None ?"}
    B -- yes --> X["raise LookupError no revision to verify"]
    B -- no --> C["verify = injected verify or default_verify()"]
    C --> D["report = await asyncio.to_thread(verify, revision, kernel, config)"]
    D --> E["return GateOutcome: verdict, report.model_dump(mode json), feedback_for(report)"]

    E -.->|"VERIFY-010<br/>Scenario: The real gate builds feedback from failing checks"| R010[["VERIFY-010"]]
    X -.->|"VERIFY-010<br/>Scenario: A crashing gate does not crash the run (the loop catches it)"| R010
```

## `verify_design_tool`

The agent-facing, read-only `verify_design` tool.

```mermaid
flowchart TD
    S(["run(args, ctx)"]) --> A["revision = ctx.project.current_revision()"]
    A --> B{"revision is None ?"}
    B -- yes --> X["raise LookupError no revision to verify, the loop turns it into a tool error"]
    B -- no --> C["report = await asyncio.to_thread(verify, revision, kernel, config)"]
    C --> D["return report.model_dump(mode json), ctx.revision stays None"]

    D -.->|"VERIFY-009<br/>Scenario: The tool reports on the current design"| R009[["VERIFY-009"]]
    D -.->|"VERIFY-009<br/>Scenario: The tool is read-only"| R009
    X -.->|"VERIFY-009<br/>Scenario: No revision, tool error"| R009
```

## `latest_report`

Finds the newest valid stored report in the event log; runs no check.

```mermaid
flowchart TD
    S(["latest_report(store, project_id)"]) --> A["runs newest first"]
    A --> B["names = step_id to name from step.started events"]
    B --> C["events newest first"]
    C --> D{"step.finished, status ok, and step named verify_design ?"}
    D -- no --> C
    D -- yes --> E{"output validates as VerificationReport ?"}
    E -- no --> C
    E -- yes --> R["return the report"]
    C -- "events exhausted" --> A
    A -- "runs exhausted" --> N["return None"]

    R -.->|"VERIFY-008<br/>Scenario: The endpoint returns the report of the current revision"| R008[["VERIFY-008"]]
    D -.->|"VERIFY-008<br/>Scenario: Malformed or failed verification steps are ignored"| R008
    E -.->|"VERIFY-008<br/>Scenario: Malformed or failed verification steps are ignored"| R008
    N -.->|"VERIFY-008<br/>Scenario: No report and unknown project"| R008
```

## `make_verification_router`

Route `GET /projects/{project_id}/verification`.

```mermaid
flowchart TD
    S(["GET /projects/id/verification"]) --> A{"project exists ?"}
    A -- no --> X["404 project not found"]
    A -- yes --> B["current = store.current_revision(), report = latest_report(...)"]
    B --> C{"report and current revision both exist ?"}
    C -- yes --> D["report = mark_stale(report, current.id)"]
    C -- no --> E
    D --> E["return revision_number or null, report or null, stale flag"]

    X -.->|"VERIFY-008<br/>Scenario: No report and unknown project"| R008[["VERIFY-008"]]
    E -.->|"VERIFY-008<br/>Scenario: No report and unknown project (report null, stale false)"| R008
    D -.->|"VERIFY-008<br/>Scenario: A newer revision invalidates the stored report"| R008
    E -.->|"VERIFY-008<br/>Scenario: The endpoint returns the report of the current revision"| R008
```

## Known gaps

- `summarize` / the summary wording (pass tally, first blocking check with `(+n more issues)`, the no-required-check line) has no scenario; VERIFY-002 pins only the verdict. `mark_stale`'s summary text is likewise only asserted to differ from the original.
- `geometry_validity` / the branch where a solid is invalid or has `volume <= 0` (`invalid solids: ...`) has no scenario; VERIFY-003.S4 covers only a `GeometryError`.
- `_kernel_checks` / a failing `geometry_validity` makes `part_interference` and `connectivity` `NOT_EVALUATED` even when it failed on an invalid solid. The spec requires this only after a `GeometryError` (VERIFY-003.S4), so the broader rule is an unspecified extension.
- `verify_revision` / any other exception raised by `kernel.build` (not by a check) makes all three kernel checks `INCONCLUSIVE` with the class name; VERIFY-007.S3 drives only a crashing `distance_mm` inside a check, not a crashing `build`.
- `contained` / the `KernelUnavailable` branch inside a single check (as opposed to a failing `build`) has no scenario of its own.
- `part_interference` and `connectivity` / both loop over every pair, with a `shortcut:` comment (O(n²), about 0.5 s for 435 pairs); no scenario or requirement states a part-count limit.
- `latest_report` / a stored report whose `revision_id` matches no existing revision and a project with a report but no revision (answer `revision_number: null`, report not marked stale) have no scenario.
- `VerificationGate.check` / the repair-round limit and the verdict handling live in `run_agent`, not here; VERIFY-010.S5 and S7 are covered in `agent-loop/architecture.md`, but a cancellation arriving while `gate.check` is awaiting (the `CancelledError` branch of `run_gate`) has no scenario (VERIFY-010.S8 covers only a cancel before the gate).
- `create_default_app` / `TIMBER_WARMUP=off` and the daemon warm-up thread (VERIFY-011 mentions the thread but no scenario asserts it) are untested; the suite turns the warm-up off in `tests/conftest.py`.
