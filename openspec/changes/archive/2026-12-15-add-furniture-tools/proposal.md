## Why

UI v2 Phase 6 (`docs/design/implementation-plan.md`): "The UI is only as honest as what the agent can build and check. The agent still only has box primitives" and three demo tools, and four of the seven checks are `NOT_EVALUATED`. This change gives the agent furniture-oriented edit tools, round and tapered parts, semantic joints with kernel geometry, deterministic checks that replace the placeholders, and a way to ask the user a blocking question. Part locks (`add-part-lock`) already guard every mutation.

## What Changes

- **Tools** (new `src/agent/furniture_tools.py`, all through the `ProjectState` port so the lock applies): `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part` (a pattern, one revision) and `add_joint`. `remove_part` also drops the joints that referenced the removed part. The system prompt describes the new tools and part kinds.
- **Part kinds**: `cylinder` (axis y, `size_mm = [d, h, d]`) and `tapered_leg` (square/rect section narrowing towards the floor by `taper_ratio`), built by the kernel, exported to GLB, drawn by the web viewport.
- **Joints** (`tenon`, `dowel`, `screw`): a semantic record stored on **both** joined parts (same id, mirrored `role`), so the lock guards both; geometry from the kernel (tenon: part gains a tenon, the partner a mortise; dowel and screw: a bore in both; hardware itself is not modelled).
- **Checks** replacing `NOT_EVALUATED`: `joint_validity` (required), `stock_fit` (warning), `tool_access` (warning, hand-tool buildability), and `external_dimensions` becomes a real dimension-conformance check that evaluates `VerifyConfig.dimension_targets`; with no targets (requirements arrive with M2) it still reports `NOT_EVALUATED` with that reason. `structural_analysis` stays `NOT_EVALUATED` (Phase 9.3). `joint_fit` is replaced by `joint_validity`.
- **Question card**: `ask_user` tool (`kind` "ask" semantics through the step name, the loop is untouched) that waits for `POST /api/runs/{run_id}/answer` without consuming iterations or LLM calls; the web shows a question card with options and a free-text answer while that step runs. Cancel and a one-hour timeout end the wait.

Out of scope: sandboxed code execution (Phase 6 optional item, sandbox design not agreed), the §26 end-to-end run with a real provider (needs a key; the scripted plant-stand story keeps working), `kind: "ask"` on the step event (M1 owns the loop), a tool inventory for `tool_access` (a fixed hand-tool assumption is stated in the message).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `backend-api`: BACKEND-API-001 (part kinds, joints) modified; BACKEND-API-045 (answer endpoint).
- `geometry`: GEOMETRY-002 modified (cylinder is supported now); GEOMETRY-010..012.
- `verification`: VERIFY-006 modified; VERIFY-013..016.
- `agent-loop`: AGENT-LOOP-042 modified; AGENT-LOOP-080..083.
- `web-frontend`: WEB-FRONTEND-009 modified (kinds); WEB-FRONTEND-080.

## Impact

`src/domain/models.py` (`Joint`, kinds, `taper_ratio`, `joints`), `src/agent/{ports.py,state.py,testing.py,parts_ops.py,furniture_tools.py (new),questions.py (new),prompts.py}`, `src/geometry/cadquery_kernel.py` (+`glb.py` only if needed), `src/verify/{models.py,checks.py,engine.py}` and a new `src/verify/design_checks.py`, `src/api/question_routes.py` (new), `src/app.py`, `src/api/app.py`, web `viewport/*`, `ask/*` (new), `App.tsx`, `i18n/en.ts`, `docs/design/event-contract.md`. Existing tests that assert the seven-check report, `joint_fit`, "box-shaped" and `kind="cylinder"` as unsupported are updated.
