# verification — Code Paths

Diagram of `src/verify/models.py`, `src/verify/checks.py`, `src/verify/design_checks.py`, `src/verify/engine.py`,
`src/verify/gate.py`, `src/verify/tool.py` and `src/api/verification_routes.py`, annotated with the requirement IDs
from `spec.md` that cover each path. One diagram per function/class.

Not diagrammed (no branching logic): the pydantic models and enums in `models.py` (`CheckStatus`, `Verdict`, `CheckResult`,
`VerificationReport`, `VerifyConfig`; covered by VERIFY-001, and the `VerifyConfig` limits by VERIFY-004..005, 014..016), the small
constructors `result`, `not_evaluated`, `placeholders`, `_blocked` and `_extents`, `default_verify` (a lazy import of
`verify_revision`) and the `CompletionGate`/`GateOutcome` port in `src/agent/ports.py`. The loop side of the gate (the check
step, repair feedback and bounded rounds, VERIFY-010.S1 to S8) is `run_agent` / `run_gate` in
`openspec/specs/agent-loop/architecture.md`; the wiring of kernel, gate and demo (VERIFY-011) is `create_default_app` and
`ScriptedProvider` there.

## `DimensionTarget`

Class: a bound on the design's overall extent along one axis; the validator rejects a target with no bound.

```mermaid
flowchart TD
    S(["DimensionTarget(axis, min_mm, max_mm)"]) --> A{"min_mm and max_mm both None ?"}
    A -- yes --> X["raise ValueError a dimension target needs min_mm or max_mm"]
    A -- no --> P["target accepted"]

    P -.->|"VERIFY-016<br/>Scenario: Targets that hold pass"| R016[["VERIFY-016"]]
```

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

## `_supports`

Edge predicate of the connectivity graph: real overlap, or a face contact large enough to be a joint.

```mermaid
flowchart TD
    S(["_supports(model, a, b, cfg)"]) --> A{"common_volume_mm3 > interference_tolerance_mm3 ?"}
    A -- yes --> T1["return True, the overlap is reported by part_interference and is not also floating"]
    A -- no --> B{"distance_mm <= contact_tolerance_mm ?"}
    B -- no --> F1["return False"]
    B -- yes --> C{"contact_area_mm2 >= min_contact_area_mm2 ?"}
    C -- yes --> T2["return True"]
    C -- no --> F2["return False, edge, corner or tiny face contact is not a joint"]

    T2 -.->|"VERIFY-005<br/>Scenario: A touching chain is connected"| R005[["VERIFY-005"]]
    B -.->|"VERIFY-005<br/>Scenario: The contact tolerance is inclusive"| R005
    F2 -.->|"VERIFY-005<br/>Scenario: Edge or corner contact does not connect"| R005
    F2 -.->|"VERIFY-005<br/>Scenario: A tiny face contact is not a joint"| R005
```

## `connectivity`

Union-find over parts joined by `_supports`.

```mermaid
flowchart TD
    S(["connectivity(model, parts, cfg)"]) --> A["every part is its own root"]
    A --> B["for every pair: _supports(model, a, b, cfg) ?"]
    B -- yes --> C["union the two roots"]
    B -- no --> D["leave apart"]
    C --> E["group parts by root, largest component first, ties by smallest first id"]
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

## `_joint_rule`

Returns the first broken rule for one joint, or `None`; called by `joint_validity` for each distinct joint id.

```mermaid
flowchart TD
    S(["_joint_rule(plain, by_id, part, joint, cfg)"]) --> A{"partner missing, or partner is the part itself ?"}
    A -- yes --> X1["return partner_missing"]
    A -- no --> B{"partner holds a joint with same id, same kind, naming the part back ?"}
    B -- no --> X2["return mirror_missing"]
    B -- yes --> C{"distance_mm(part, partner) > contact_tolerance_mm ?"}
    C -- yes --> X3["return not_touching"]
    C -- no --> D["axis from joint.axis, section = width for a hole, else max of width and thickness or width"]
    D --> E["for part, then partner: bounding box from the joint-free build"]
    E --> F{"position_mm outside the bounding box on any axis, within the contact tolerance ?"}
    F -- yes --> X4["return off_part"]
    F -- no --> G{"length_mm / 2 > extent along the joint axis ?"}
    G -- yes --> X5["return too_long"]
    G -- no --> H{"section > smaller of the two other extents ?"}
    H -- yes --> X6["return too_wide"]
    H -- no --> I{"both parts checked ?"}
    I -- no --> E
    I -- yes --> OK["return None"]

    X1 -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013[["VERIFY-013"]]
    X2 -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013
    X3 -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013
    X5 -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013
    X6 -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013
    OK -.->|"VERIFY-013<br/>Scenario: No joints is a vacuous pass, a valid joint passes"| R013
```

## `joint_validity`

```mermaid
flowchart TD
    S(["joint_validity(kernel, parts, cfg)"]) --> A{"any part has a joint ?"}
    A -- no --> P1["PASS no joints are modelled"]
    A -- yes --> B["plain = kernel.build of the parts with joints removed"]
    B --> C["for each joint, skip ids already seen: _joint_rule(...)"]
    C --> D{"a rule broke ?"}
    D -- yes --> E["record joint_id and rule, add both part ids to the involved list"]
    D -- no --> F["joint counted as valid"]
    E --> G{"any failure recorded ?"}
    F --> G
    G -- no --> P2["PASS n joints are valid"]
    G -- yes --> X["FAIL message names the first joint id and its rule, part_ids of both parts, details.joints"]

    P1 -.->|"VERIFY-013<br/>Scenario: No joints is a vacuous pass, a valid joint passes"| R013[["VERIFY-013"]]
    P2 -.->|"VERIFY-013<br/>Scenario: No joints is a vacuous pass, a valid joint passes"| R013
    X -.->|"VERIFY-013<br/>Scenario: Broken joints fail with the rule that broke"| R013
```

## `stock_fit`

Non-required; needs no kernel.

```mermaid
flowchart TD
    S(["stock_fit(parts, cfg)"]) --> A["per part: size_mm sorted largest first against length, width, thickness limits"]
    A --> B{"a size exceeds its limit ?"}
    B -- yes --> C["record part as offender, keep the first message, stop checking that part"]
    B -- no --> D["part fits"]
    C --> E{"any offender ?"}
    D --> E
    E -- no --> P["PASS every part fits standard stock, required false"]
    E -- yes --> W["WARNING first offender and the limit it exceeds, never FAIL, part_ids of offenders"]

    P -.->|"VERIFY-014<br/>Scenario: Ordinary parts fit"| R014[["VERIFY-014"]]
    W -.->|"VERIFY-014<br/>Scenario: An oversized part warns, the verdict is not blocked"| R014
```

## `tool_access`

Non-required; needs no kernel.

```mermaid
flowchart TD
    S(["tool_access(parts, cfg)"]) --> A["per part"]
    A --> B{"any rotation angle not a multiple of 90 degrees ?"}
    B -- yes --> R1["reason angled_cut"]
    B -- no --> C{"part.kind is cylinder ?"}
    R1 --> C
    C -- yes --> R2["reason turned_part"]
    C -- no --> D{"a dowel or screw joint with width_mm > max_drill_mm ?"}
    R2 --> D
    D -- yes --> R3["reason drill_too_large"]
    D -- no --> E{"any reason recorded ?"}
    R3 --> E
    E -- no --> P["PASS no part or joint needs more, message states the hand-tool assumption"]
    E -- yes --> W["WARNING first id and reason plus the assumption, part_ids de-duplicated, details.reasons"]

    P -.->|"VERIFY-015<br/>Scenario: A rectilinear design passes"| R015[["VERIFY-015"]]
    W -.->|"VERIFY-015<br/>Scenario: Angled, turned and oversized-bore parts warn"| R015
```

## `external_dimensions`

```mermaid
flowchart TD
    S(["external_dimensions(model, parts, cfg)"]) --> A{"dimension_targets empty ?"}
    A -- yes --> N["NOT_EVALUATED no dimension requirements are recorded yet, required false"]
    A -- no --> B["boxes = bounding box of every part"]
    B --> C["per target: actual = overall extent along its axis"]
    C --> D{"actual below min_mm or above max_mm ?"}
    D -- yes --> E["record axis, actual_mm, min_mm, max_mm"]
    D -- no --> F["target holds"]
    E --> G{"any miss ?"}
    F --> G
    G -- no --> P["PASS the overall size meets every target"]
    G -- yes --> X["FAIL message names the first miss, details.misses"]

    N -.->|"VERIFY-016<br/>Scenario: No targets, nothing claimed"| R016[["VERIFY-016"]]
    P -.->|"VERIFY-016<br/>Scenario: Targets that hold pass"| R016
    X -.->|"VERIFY-016<br/>Scenario: A missed target demands repair"| R016
```

## `_required`

Decides whether a check id counts toward the verdict in the engine's blocked and error branches.

```mermaid
flowchart TD
    S(["_required(check_id, cfg)"]) --> A{"check_id is external_dimensions ?"}
    A -- yes --> B["return bool(cfg.dimension_targets)"]
    A -- no --> C["return check_id is not stock_fit or tool_access"]

    B -.->|"VERIFY-016<br/>Scenario: No targets, nothing claimed"| R016[["VERIFY-016"]]
    C -.->|"VERIFY-006<br/>Scenario: Unevaluated areas are visible"| R006[["VERIFY-006"]]
```

## `_kernel_checks`

Runs the five kernel-dependent checks in order, each inside `contained`.

```mermaid
flowchart TD
    S(["_kernel_checks(revision, model, kernel, cfg)"]) --> A["next of geometry_validity, part_interference, connectivity, joint_validity, external_dimensions"]
    A --> B["out.append(contained(check_id, run, KernelUnavailable))"]
    B --> C{"out[0] is FAIL ?"}
    C -- yes --> D["return out plus NOT_EVALUATED blocked by geometry_validity for the checks not yet run"]
    C -- no --> E{"more checks ?"}
    E -- yes --> A
    E -- no --> F["return the five results"]

    D -.->|"VERIFY-003<br/>Scenario: A kernel GeometryError is a geometry failure naming the part (later checks NOT_EVALUATED)"| R003[["VERIFY-003"]]
    B -.->|"VERIFY-007<br/>Scenario: A crashing check is contained and does not leak its message"| R007[["VERIFY-007"]]
    F -.->|"VERIFY-006<br/>Scenario: Unevaluated areas are visible"| R006[["VERIFY-006"]]
```

## `verify_revision`

Synchronous, deterministic engine; imports no agent, LLM or network code.

```mermaid
flowchart TD
    S(["verify_revision(revision, kernel, config)"]) --> A["schema = schema_validity(parts)"]
    A --> B{"schema is FAIL ?"}
    B -- yes --> C["kernel checks and stock_fit, tool_access all NOT_EVALUATED, blocked by schema_validity"]
    B -- no --> D["model = kernel.build(parts), then _kernel_checks"]
    D -- "GeometryError" --> E["geometry_validity FAIL naming the part, the other four kernel checks NOT_EVALUATED"]
    D -- "KernelUnavailable" --> F["the five kernel checks INCONCLUSIVE geometry kernel unavailable"]
    D -- "any other Exception" --> G["the five kernel checks INCONCLUSIVE with the exception class name"]
    D --> H1["stock_fit and tool_access via contained"]
    E --> H1
    F --> H1
    G --> H1
    C --> H["checks = schema, rest, structural_analysis placeholder NOT_EVALUATED"]
    H1 --> H
    H --> I["verdict = decide(checks), summary = summarize(...)"]
    I --> J["return VerificationReport bound to revision id and number"]

    C -.->|"VERIFY-006<br/>Scenario: Unevaluated areas are visible (blocking extends to VERIFY-013..016)"| R006[["VERIFY-006"]]
    C -.->|"VERIFY-003<br/>Scenario: An empty design fails and blocks the kernel checks"| R003[["VERIFY-003"]]
    E -.->|"VERIFY-003<br/>Scenario: A kernel GeometryError is a geometry failure naming the part"| R003
    F -.->|"VERIFY-007<br/>Scenario: An unavailable kernel yields an inconclusive verdict"| R007[["VERIFY-007"]]
    H -.->|"VERIFY-006<br/>Scenario: Unevaluated areas are visible"| R006
    H1 -.->|"VERIFY-014<br/>Scenario: An oversized part warns, the verdict is not blocked"| R014[["VERIFY-014"]]
    H1 -.->|"VERIFY-015<br/>Scenario: Angled, turned and oversized-bore parts warn"| R015[["VERIFY-015"]]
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

Finds the newest valid stored report in the event log, optionally bound to one revision; runs no check.

```mermaid
flowchart TD
    S(["latest_report(store, project_id, revision_id)"]) --> A["runs newest first"]
    A --> B["names = step_id to name from step.started events"]
    B --> C["events newest first"]
    C --> D{"step.finished, status ok, and step named verify_design ?"}
    D -- no --> C
    D -- yes --> E{"output validates as VerificationReport ?"}
    E -- no --> C
    E -- yes --> F{"revision_id is None, or report.revision_id equals it ?"}
    F -- no --> C
    F -- yes --> R["return the report"]
    C -- "events exhausted" --> A
    A -- "runs exhausted" --> N["return None"]

    R -.->|"VERIFY-008<br/>Scenario: The endpoint returns the report of the current revision"| R008[["VERIFY-008"]]
    D -.->|"VERIFY-008<br/>Scenario: Malformed or failed verification steps are ignored"| R008
    E -.->|"VERIFY-008<br/>Scenario: Malformed or failed verification steps are ignored"| R008
    N -.->|"VERIFY-008<br/>Scenario: No report and unknown project"| R008
    F -.->|"VERIFY-012<br/>Scenario: An older revision keeps its own report"| R012[["VERIFY-012"]]
    N -.->|"VERIFY-012<br/>Scenario: A revision that was never verified has no report"| R012
```

## `make_verification_router`

Routes `GET /projects/{project_id}/verification` and `GET /projects/{project_id}/revisions/{number}/verification`.

```mermaid
flowchart TD
    S(["GET /projects/id/verification"]) --> A{"project exists ?"}
    A -- no --> X["404 project not found"]
    A -- yes --> B["current = store.current_revision(), report = latest_report(store, project_id)"]
    B --> C{"report and current revision both exist ?"}
    C -- yes --> D["report = mark_stale(report, current.id)"]
    C -- no --> E
    D --> E["return revision_number or null, report or null, stale flag"]

    X -.->|"VERIFY-008<br/>Scenario: No report and unknown project"| R008[["VERIFY-008"]]
    E -.->|"VERIFY-008<br/>Scenario: No report and unknown project (report null, stale false)"| R008
    D -.->|"VERIFY-008<br/>Scenario: A newer revision invalidates the stored report"| R008
    E -.->|"VERIFY-008<br/>Scenario: The endpoint returns the report of the current revision"| R008
    E -.->|"VERIFY-012<br/>Scenario: An older revision keeps its own report (project-level answer still the newest report)"| R012[["VERIFY-012"]]
```

```mermaid
flowchart TD
    S(["GET /projects/id/revisions/n/verification"]) --> A{"project exists ?"}
    A -- no --> X1["404 project not found"]
    A -- yes --> B{"store.get_revision(project_id, n) exists ?"}
    B -- no --> X2["404 revision not found"]
    B -- yes --> C["report = latest_report(store, project_id, revision.id)"]
    C --> D["return revision_number n, report or null, stale always false"]

    X1 -.->|"VERIFY-012<br/>Scenario: Unknown targets are 404"| R012[["VERIFY-012"]]
    X2 -.->|"VERIFY-012<br/>Scenario: Unknown targets are 404"| R012
    D -.->|"VERIFY-012<br/>Scenario: An older revision keeps its own report"| R012
    D -.->|"VERIFY-012<br/>Scenario: A revision that was never verified has no report"| R012
```

## Known gaps

- `summarize` / the summary wording (pass tally, first blocking check with `(+n more issues)`, the no-required-check line) has no scenario; VERIFY-002 pins only the verdict. `mark_stale`'s summary text is likewise only asserted to differ from the original.
- `DimensionTarget` / rejecting a target with neither `min_mm` nor `max_mm` is stated in VERIFY-016 but no scenario exercises it.
- `geometry_validity` / the branch where a solid is invalid or has `volume <= 0` (`invalid solids: ...`) has no scenario; VERIFY-003.S4 covers only a `GeometryError`.
- `_kernel_checks` / a failing `geometry_validity` makes the other four kernel checks `NOT_EVALUATED` even when it failed on an invalid solid. The spec requires this only after a `GeometryError` (VERIFY-003.S4), so the broader rule is an unspecified extension.
- `_joint_rule` / the `off_part` rule (`position_mm` outside a part's bounding box) is described in VERIFY-013 but named in no scenario (S2 lists only `partner_missing`, `mirror_missing`, `not_touching`, `too_long`, `too_wide`).
- `_joint_rule` / a joint with `role == "hole"` is sized by `width_mm` alone (no `thickness_mm`), and a partner equal to the part itself yields `partner_missing`; neither is in the spec text.
- `joint_validity` / a joint id declared on more than one part is evaluated once, from the first part that holds it, and `part_ids` omits a partner id that does not exist; neither is in a requirement. A `GeometryError` or `KernelUnavailable` raised by its own second `kernel.build` is contained as `INCONCLUSIVE` (class name or "geometry kernel unavailable") with no scenario.
- `tool_access` / the angle test tolerates 1e-6 degrees, and each oversized dowel or screw joint adds its own `drill_too_large` reason (the same part id can repeat in `details.reasons`); not in the spec.
- `stock_fit` / only the first exceeded dimension of a part is reported, and the `WARNING` message appends "(needs a glue-up or special order)"; the spec asks only that the message names the first offender and the limit.
- `external_dimensions` / a target with only `min_mm` or only `max_mm`, and several targets missing at once, have no scenario (S3 misses one target).
- `verify_revision` / when `kernel.build` raises `KernelUnavailable` or any other exception, `external_dimensions` without targets becomes `INCONCLUSIVE` (non-required) rather than `NOT_EVALUATED` as VERIFY-006 and VERIFY-016 state; VERIFY-007.S2 lists only three kernel checks as `INCONCLUSIVE`, though five are.
- `verify_revision` / `stock_fit` and `tool_access` still run when the kernel is unavailable, crashes or fails to build (they need no kernel); VERIFY-007 does not say so. VERIFY-007.S3 says the report holds "the other six checks", but the report now holds nine.
- `contained` / the `KernelUnavailable` branch inside a single check (as opposed to a failing `build`) has no scenario of its own.
- `part_interference` and `connectivity` / both loop over every pair, with a `shortcut:` comment on the first (O(n²), about 0.5 s for 435 pairs); no scenario or requirement states a part-count limit.
- `latest_report` / a stored report whose `revision_id` matches no existing revision and a project with a report but no revision (the project-level answer has `revision_number: null` and the report is not marked stale) have no scenario.
- `VerificationGate.check` / the repair-round limit and the verdict handling live in `run_agent`, not here; VERIFY-010.S5 and S7 are covered in `agent-loop/architecture.md`, but a cancellation arriving while `gate.check` is awaiting (the `CancelledError` branch of `run_gate`) has no scenario (VERIFY-010.S8 covers only a cancel before the gate).
- `create_default_app` / `TIMBER_WARMUP=off` and the daemon warm-up thread (VERIFY-011 mentions the thread but no scenario asserts it) are untested; the suite turns the warm-up off in `tests/conftest.py`.
