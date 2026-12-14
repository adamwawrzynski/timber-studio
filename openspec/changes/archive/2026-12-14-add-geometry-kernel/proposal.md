## Why

Today a `Part` is only JSON: the viewport draws boxes straight from `size_mm`/`position_mm`, and nothing in the backend knows
what the design looks like as a solid. `final-plan.md` §7-8 and §25 M1 want a real CAD kernel behind a port, usable without the
agent, and §12 wants geometry validation that does not depend on the LLM. This change adds that kernel (`geometry` capability):
build a solid per part, measure it, compare parts (overlap, distance), tessellate, and serve a GLB model per revision. The
verification gate (`add-verification-gate`) is its first consumer; the GLB endpoint is what a later GLB-based viewport loads.

## What Changes

- Add `src/geometry/`: a `GeometryKernel` port (`build(parts) -> BuiltModel`) and a CadQuery adapter. A `BuiltModel` answers
  `measure(part_id)` (volume, world bounding box, validity), `common_volume_mm3(a, b)`, `distance_mm(a, b)` and `mesh(part_id)`.
  Placement matches the viewport exactly: millimetres, y up, `position_mm` is the box centre, rotation in three.js `XYZ` Euler order.
- Add a deterministic GLB writer (`src/geometry/glb.py`, stdlib only): one node per part named by its part id, metres, y up,
  colour as base colour factor, byte-identical output for identical input.
- Add `GET /api/projects/{id}/revisions/{number}/model.glb` (new router in `src/api/geometry_routes.py`): the revision's parts as a
  GLB, generated at most once per process per revision, computed off the event loop, `503` when the kernel is unavailable.
- Import is lazy: `import src.geometry` never imports `cadquery`/OCP; a missing or broken kernel raises `KernelUnavailable` on first
  use, so the backend still starts (first-ever OCP import measured at 103-107 s for CadQuery in the sandbox, 3.3-3.6 s warm).
- Close the open "CadQuery vs build123d" question: **CadQuery**, the user's decision (the plan's preference and the library LLMs know best); an
  earlier spike favoured build123d on footprint (see `design.md` for both sets of numbers). Isolated behind the port, so the choice stays reversible.
- Tooling: add runtime dependency `cadquery` (pulls the OCP kernel, vtk and casadi); no other new dependency.

Out of scope (follow-ups, see `design.md`): new part kinds (cylinder, tapered, holes, joinery), a GLB-based viewport in the web app,
persisted geometry artifacts and STEP/BREP export, executable custom generators and their sandbox, `create_app`-level feature flags.

## Capabilities

### New Capabilities
- `geometry`: the CAD kernel port and adapter, deterministic measurements and pairwise queries, tessellation, the GLB writer and the
  per-revision model endpoint.

### Modified Capabilities
<!-- none: Part, Revision and the event contract are unchanged; the only edit to an existing module is an additive create_app(kernel=...) keyword. -->

## Impact

- New code: `src/geometry/`, `src/api/geometry_routes.py`; one additive keyword in `src/api/app.py::create_app` (`kernel`, default `None` → the route answers 503); new tests `tests/test_geometry_*.py`.
- `pyproject.toml` / `uv.lock`: `cadquery>=2.8,<3` (and its transitive `cadquery-ocp<8.0`, vtk, casadi, scipy, matplotlib, …; measured 1.3 GB for a venv holding just cadquery plus numpy/trimesh, 45 packages).
- `docs/design/event-contract.md`: one new endpoint row, marked "slice 2" (the event schema is untouched).
- `add-verification-gate` consumes `GeometryKernel`; it is implemented after this change's Group A.
- No ADR: no earlier architectural decision is superseded (the plan prefers CadQuery; the user confirmed it, and the comparison with build123d is recorded in `design.md`).
