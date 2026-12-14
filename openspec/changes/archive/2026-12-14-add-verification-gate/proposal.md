## Why

Today the agent decides when it is done: `run_agent` ends the run `completed` as soon as the model stops calling tools, and nothing checks
the design. `final-plan.md` §15 requires an independent verification gate (the agent may *report* readiness, the harness decides), §12 wants
geometry validation that does not depend on the LLM and is bound to a concrete revision, and CLAUDE.md names the gate's outcomes: Pass, Repair
or Inconclusive. This change adds that gate for the geometry we have: deterministic checks over a `Revision`, a verdict, a repair loop that
feeds structured findings back to the agent, and a staleness rule that invalidates results when the design changes (§12 "after a change the
results are invalidated and recomputed"). It builds on `add-geometry-kernel` (overlap, distance, validity) and reuses the existing event stream, so the
web app shows it as an ordinary step with no change in this change; the dedicated verdict display (pill, drawer checks, top-bar chip) is the separate web-only change `add-verdict-ui`.

## What Changes

- Add `src/verify/`: report models (`CheckStatus` incl. `PASS/FAIL/WARNING/NOT_EVALUATED/INCONCLUSIVE/STALE` per §15, `Verdict` = `PASS/REPAIR/INCONCLUSIVE`),
  `VerifyConfig`, a pure `decide(checks)` verdict rule, and the engine `verify_revision(revision, kernel, config)`.
- Four required checks - `schema_validity`, `geometry_validity`, `part_interference` (forbidden penetration, face contact allowed), `connectivity` (no floating
  parts) - plus three always-listed non-required checks `external_dimensions`, `joint_fit`, `structural_analysis` reported `NOT_EVALUATED`, so a `PASS`
  never claims more than was verified.
- Fail-safe engine: no LLM, agent or network imports; kernel unavailable → `INCONCLUSIVE`; a crashing check is contained and reports only its exception class name.
- Staleness: a report is bound to one revision; `mark_stale` turns it into an all-`STALE`, `INCONCLUSIVE` copy once the project moves on;
  `GET /api/projects/{id}/verification` returns the latest report for the current revision (or the stale one), derived from the append-only event log (no new table).
- Agent integration: a read-only `verify_design` tool, and a **completion gate** in `run_agent`: when the model ends its turn after the run changed the design,
  the loop runs the gate as a `kind="check"` step; `REPAIR` feeds the findings back (default 2 repair rounds, still bounded by the normal budget); `PASS` /
  `INCONCLUSIVE` completes the run. `ProjectState` gains `current_revision()`.
- Composition: `create_default_app()` wires kernel + gate + tool + routes, `TIMBER_VERIFY=off` disables the gate; the scripted demo gains a repair story
  (shelves first collide with the uprights, then are narrowed) so the web app shows `REPAIR` → `PASS` without any API key.

Out of scope: user requirements and `external_dimensions`, joints/`joint_fit`, structural analysis, per-part (dependency-graph) invalidation, a new
terminal run status for "unverified", the web verdict display beyond what `add-verdict-ui` draws (Analysis tab, check popover), the §20 eval harness, a dedicated verifier process/sandbox.

## Capabilities

### New Capabilities
- `verification`: report model, verdict rule, the deterministic checks, the fail-safe engine, staleness and its read endpoint, the `verify_design` tool and
  the completion gate (including its wiring in the default app).

### Modified Capabilities
<!-- none by delta: the agent loop gains an optional `gate` parameter and the `ProjectState` port a `current_revision()` method. Existing AGENT-LOOP and
     BACKEND-API requirements keep holding verbatim because the new behaviour is inactive without a gate and adds no event type (the check step uses the
     already-reserved `kind="check"`), so their text does not change; the new behaviour is specified as VERIFY-009/010/011. -->

## Impact

- New code: `src/verify/` (`models.py`, `checks.py`, `engine.py`, `gate.py`, `tool.py`), `src/api/verification_routes.py`; tests `tests/test_verify_*.py`, `tests/test_agent_gate.py`, `tests/test_api_verification.py`.
- Edited existing files (all additive): `src/agent/ports.py` (`CompletionGate`, `GateOutcome`, `ProjectState.current_revision`), `src/agent/state.py`, `src/agent/testing.py`,
  `src/agent/loop.py` (gate hook), `src/agent/runner.py` (`make_runner(..., gate=None)`), `src/agent/providers/scripted.py` (two more `plant_stand` turns),
  `src/api/app.py` (include the verification router), `src/app.py` (composition).
- `docs/design/event-contract.md`: a marked "slice 2" section (check step shape, the verification endpoint, port change); the event schema is untouched.
- Depends on `add-geometry-kernel` (Groups A and B must exist first). Must be implemented **after** `harden-backend-and-agent` and `add-openai-provider` land, because they also edit `src/agent/loop.py`, `src/app.py` and the provider tests.
- No ADR: no earlier architectural decision is superseded; the "agent decides, deterministic engines compute" principle is what this change implements.
