## Context

`final-plan.md` §15: the agent may report readiness but the harness decides; statuses `PASS / FAIL / WARNING / NOT_EVALUATED / INCONCLUSIVE / STALE`; a
design without the required analysis may be saved as a concept but is not "verified". §12: validation is independent of the agent, bound to a concrete
revision, and invalidated after a change. CLAUDE.md: the gate "returns Pass, Repair or Inconclusive". Slice 1 has no gate: `run_agent` completes when the
model stops asking for tools. This change adds the smallest real gate on top of `add-geometry-kernel`, with the same shape the plan describes, restricted
to what can be checked without user requirements, joints or physics.

## Model

```
CheckResult        { check_id, status, required, message, part_ids[], details{} }
VerificationReport { revision_id, revision_number, verdict, stale, summary, checks[] }     # summary: one line, shown by the existing run card
decide(checks) -> Verdict:  required FAIL → REPAIR | required INCONCLUSIVE/NOT_EVALUATED/STALE or no required check → INCONCLUSIVE | else PASS
```

Two vocabularies on purpose: per-check statuses are §15's six; the verdict is the three-way outcome of the gate. `WARNING` exists for later rules (§11 woodworking
rules) and never blocks. `PASS` means "all *required* checks passed"; the three always-present `NOT_EVALUATED` checks make the limits of that claim visible in the report.

## Checks (module `src/verify/checks.py`, order fixed by VERIFY-006)

| check_id | required | evaluates | status rules |
|---|---|---|---|
| `schema_validity` | yes | the `Part` schema re-validated on the stored data, unique ids, non-empty | FAIL on empty / duplicate / invalid; blocks kernel checks (`NOT_EVALUATED`) |
| `geometry_validity` | yes | kernel builds all parts; `is_valid`, volume > 0 | FAIL names parts; `GeometryError` → FAIL with its part id |
| `part_interference` | yes | `common_volume_mm3` for all pairs, tolerance 1 mm³ | FAIL lists pairs + volumes; contact = PASS |
| `connectivity` | yes | contact graph via `distance_mm ≤ 0.5 mm` | FAIL lists components and floating parts |
| `external_dimensions`, `joint_fit`, `structural_analysis` | no | nothing yet | always `NOT_EVALUATED` with a reason |

`part_interference` treats every overlap as forbidden because slice 1 has no joint model (§12 asks to separate contact, fit and forbidden penetration); when joints
arrive, intended overlaps are excluded by joint id, not by loosening the tolerance. Pair loops are O(n²) (`shortcut:` comment; 435 pairs = 0.52 s with CadQuery in the spike).

## Engine (`src/verify/engine.py`)

`verify_revision(revision, kernel, config)`: run `schema_validity`; if it passes, `kernel.build(parts)` once, then each kernel check against the shared `BuiltModel`,
each in its own `try`: `KernelUnavailable` → the check is `INCONCLUSIVE("geometry kernel unavailable")`; `GeometryError` from `build` → `geometry_validity` FAIL and the others
`NOT_EVALUATED`; any other exception → `INCONCLUSIVE(<ClassName>)`. Then `verdict = decide(checks)` and `summary` (e.g.
`REPAIR - part_interference: P-004 overlaps P-002 by 28 800 mm³ (+1 more issue)`, or `PASS - 4 of 4 required checks passed, 3 not evaluated`). The module imports only
`src.domain`, `src.geometry` (port types) and the stdlib - VERIFY-007.S1 asserts that in a fresh interpreter. No clock, randomness or I/O, so reports are equal for equal input.

## Staleness (`mark_stale`, endpoint)

Granularity is the whole report: any new revision makes the previous report stale. Per-part invalidation through a dependency graph (§12 "docelowo") is a later
optimisation; it would key results by the fingerprint of the parts each check reads, which fits the `part_ids` already in each `CheckResult`.

Where reports live: nowhere new. A report is the `output` of the `verify_design` step, so it is persisted by the existing append-only event log and replay
stays the single source of truth (no second store to keep in sync with revisions, §"project state vs conversation state"). `GET /api/projects/{id}/verification`
scans runs newest-first and events newest-first for a `step.finished` named `verify_design` (status `ok`) whose `output` validates as a report. `shortcut:` this is
O(events of the newest run that has a report) - fine for one-digit run counts; add a `last_verification` column or table when the Analysis view needs history.
It returns `{revision_number, report, stale}`; the stale view is computed on read (`mark_stale`), so storage never has to be rewritten when a revision lands.

## Completion gate in the loop

```
run_agent(..., gate: CompletionGate | None = None)
at "model ended the turn with no tool calls":
    if gate is None or revisions_created == 0:                 return finish("completed")      # unchanged behaviour
    if cancelled():                                            return finish("cancelled")
    step = emit step.started(kind="check", name="verify_design", input={}); outcome = await gate.check(project)   # error → step.finished(error), finish("completed")
    emit step.finished(ok, output=outcome.report)
    if outcome.verdict == "REPAIR" and repair_rounds < gate.max_repair_rounds:
        repair_rounds += 1; messages.append(user(outcome.feedback)); continue                 # next provider turn; iteration budget applies
    return finish("completed")
```

- Reuses the reserved `kind="check"`, so no new event type: `BACKEND-API-001` (seven types), the SSE, the replay and the web reducer need no change; the run card
  already prints `output.summary` for any step (`format.ts::summarize`), the drawer shows the raw report.
- `revisions_created` is a loop counter incremented where `revision.created` is emitted. Chat-only runs are therefore never gated.
- `GateOutcome.feedback` is built by the gate from failing/inconclusive required checks, e.g. `part_interference: FAIL - P-004 overlaps P-002 by 28800 mm³`; it contains
  ids, numbers and check ids only (no model text, no secrets).
- Check steps are not tool calls: they do not count toward `max_tool_calls` or `usage.tool_calls`, but each repair round costs a provider call, so `max_iterations`
  (default 8) caps the whole repair loop; the demo uses 6 iterations.
- `VerificationGate.check` calls `verify_revision` through `asyncio.to_thread` (OCC is CPU-bound); a hard per-check timeout needs a subprocess and is not attempted
  (`asyncio.wait_for` would only abandon the result - noted risk, same as `add-geometry-kernel`).
- Terminal status stays `completed` even when the last verdict is `REPAIR` or `INCONCLUSIVE`: the *run* did what it could; the *design* is unverified. Honest display
  of "concept, not verified" (§15) is therefore a web concern fed by the check step and `/verification`; the user decided to show it in this slice, as the
  verdict pill specified in `add-verdict-ui` (which consumes the typed report shape defined here and in the event contract).

## `verify_design` tool

Same engine, agent-callable (so the model can self-check before it answers; the gate still has the last word). Registered in the composition root next to
`default_tools()`; needs the kernel, hence `verify_design_tool(kernel, config)` instead of an entry in `default_tools()` (which stays dependency-free). The step
it produces is a normal `kind="tool"` step named `verify_design`; the endpoint matches on name + output shape, so tool-initiated and gate-initiated reports are treated alike.

## Demo (scripted provider)

`plant_stand` keeps turns 1-4 (base, uprights, three 300 mm-wide shelves that intersect the 40 mm uprights, summary) so gate-less behaviour is unchanged. Turns 5-6 are
consumed only after a `REPAIR`: remove `P-004`..`P-006`, add three 220 mm-wide shelves (they touch the uprights' inner faces at `x = ±110`), summary. With the real
kernel the run shows: check #1 `REPAIR (part_interference: 6 pairs)`, fix, check #2 `PASS`. Tool calls 12 ≤ 20, iterations 6 ≤ 8.

## Composition and tests

`create_default_app()` builds one `CadQueryKernel`, `VerificationGate(kernel)` (unless `TIMBER_VERIFY=off`), `[*default_tools(), verify_design_tool(kernel)]`, mounts the
geometry and verification routers, and starts a daemon thread that calls `kernel.build([])` (the first call imports cadquery - ~3.5 s warm, ~103 s on a cold sandbox venv, so the warm-up is mandatory; any failure is swallowed - the first real call reports it).
`tests/conftest.py` sets `TIMBER_WARMUP=off` so unit tests do not pay the import in the background. Engine tests use the real kernel for geometry facts and a recording
double for failure paths; loop tests use a stub `CompletionGate`; only VERIFY-009.S1, VERIFY-010.S9 and VERIFY-011.S1 need the real kernel in an agent run.

## Decisions and risks

- Gate inside the loop rather than a separate graph node: LangGraph is deferred (contract "Decisions"); the hook is a few lines and moves into a graph node later.
- No new event type or status keeps three capabilities untouched; the price is that "unverified" is derived, not first-class. If the user wants a first-class status
  (`run.finished.status = "unverified"` or `verification.completed`), that is a deliberate follow-up touching BACKEND-API-001/008, the web reducer and run card.
- Touching boxes are "connected" within 0.5 mm; a rotated box has no tolerance trouble because distances are exact solids' distances, not bounding boxes.
- The gate can make a good design look bad when the demo lacks joints (every overlap is a failure). Acceptable for slice 2 because designs are boxes; joint-aware overlap
  rules are part of the joinery milestone.
- Conflicts with in-flight changes: `harden-backend-and-agent` edits `src/agent/loop.py` (cancellation before the provider call) and `add-openai-provider` edits `src/app.py`;
  both land first, this change is rebased on them (see tasks, conventions).
- Accepted divergences from canonical text, found in the conflict pass (none is a contradiction; each is additive):
  - `BACKEND-API-008` sets `usage.tool_calls` of a *backend-generated* `run.finished` (crash path only) to the number of `step.started` events, which would now include `kind="check"` steps,
    while the loop's own `usage.tool_calls` counts tool steps only (`AGENT-LOOP-001`, VERIFY-010). The crash-path figure is already approximate ("the backend does not know model usage");
    if exactness matters, count only `kind="tool"` in `RunManager` in a later change.
  - The canonical `AGENT-LOOP-012` lists three parameters for `make_runner`; the optional fourth (`gate=None`) is specified by VERIFY-010 and leaves AGENT-LOOP-012.S3 passing unchanged.
  - The canonical `AGENT-LOOP-011` text still says `TIMBER_PROVIDER` is `scripted` or `anthropic`; `openai` was added by AGENT-LOOP-021 and `TIMBER_VERIFY` / `TIMBER_WARMUP` are added here (VERIFY-011).
    A future MODIFIED of AGENT-LOOP-011 should merge all three.
