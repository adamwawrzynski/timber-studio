## Why
Phase 9.2 of `docs/design/implementation-plan.md` (screen 20). The Assembly tab is rendered but disabled; nothing tells the user in what order a design can be put together or whether a part can be moved into place at all.

## What Changes
- New capability `assembly`: a deterministic **assembly plan** derived from a revision's parts and joints (no new stored data): an ordered list of steps, one part per step, each with an approach direction, the joints and tools it needs, and a motion check.
- Motion model (the only one supported): a part slides in a straight line along one world axis, from outside the assembled model to its final pose. The check samples the path with the kernel and reports **clear**, **blocked** (and by which part) or **inconclusive** ("not proven within the supported motion model", never "impossible").
- Kernel port gets one query, `sweep_blocker` (GEOMETRY-014).
- `GET /api/projects/{id}/revisions/{n}/assembly` returns the plan.
- Web: the Assembly tab becomes selectable. The chat is **shared** with Design (separate per-tab threads, plan 9.1, are left out). The viewport shows the parts placed so far plus the moving part; a scrubber (prev / next / play) and a step card sit over the viewport. Under `prefers-reduced-motion` steps jump instead of sliding. Analysis stays disabled.
- Decision: **no agent tool and no gate check** in this change; the plan is derived on read. Revisit when the agent should propose or edit sequences.

## Capabilities
### New Capabilities
- `assembly`: ASSEMBLY-001..005.
### Modified Capabilities
- `geometry`: ADDED GEOMETRY-014.
- `web-frontend`: MODIFIED WEB-FRONTEND-001 (Assembly is no longer unavailable); ADDED WEB-FRONTEND-190..193.

## Impact
`src/assembly/` (new), `src/api/assembly_routes.py` (new) + `src/api/app.py`, `src/geometry/kernel.py` + `cadquery_kernel.py`, `web/src/assembly/` (new), `TopBar.tsx` (tab state), `App.tsx` (tab state, viewport inputs), `Viewport.tsx` (`extraOffsetsMm` prop), `web/src/api/{client,types}.ts`, `i18n/en.ts`, `docs/design/implementation-plan.md`.
