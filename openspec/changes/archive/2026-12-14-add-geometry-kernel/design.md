## Context

Slice 1 stores parts as JSON boxes and lets Three.js draw them (`partToMesh`, WEB-FRONTEND-009). `final-plan.md` §8 wants an independent
CAD module ("available without starting the agent"), preferably CadQuery, and asks to verify build123d. §12 wants geometry validation that
is independent of the agent. This change builds that module for the geometry we already have (`Part.kind = "box"`, rotated and placed) and
proves the pipeline end to end: parts → solids → measurements / overlap / mesh → GLB over HTTP. It deliberately adds **no new part kinds**
and **no web change**: with boxes only, a GLB viewport would look identical to today's, so it is deferred together with new kinds (see
Follow-ups). The first consumer is `add-verification-gate`.

## Decision: CadQuery (user's choice; spike numbers as context)

The user chose **CadQuery** (the preference in `final-plan.md` §8, and the library LLMs know best, which matters when the model writes custom
generators in M3). An earlier spike recommended build123d on footprint; that recommendation is **overridden by the user**, not refuted: the table
is kept as context for the cost the choice carries. The spec text (`GeometryKernel`, `BuiltModel`) is kernel-agnostic, so switching later is one
adapter file.

Spike on this machine (macOS arm64, Python 3.11.13, `uv` 0.7.12, throwaway venvs under `$TMPDIR`, not committed; both venvs also held
`numpy` + `trimesh`, and the installs ran concurrently with a cold uv cache, so install times are indicative). Test model: a
`600 × 400 × 18` panel with an `Ø8 × 10` blind dowel hole plus a `40 × 40 × 720` leg overlapping a corner; exports the pair to GLB.

| | CadQuery 2.8.0 (chosen) | build123d 0.14.0 (not chosen) |
|---|---|---|
| OCP kernel | `cadquery-ocp` 7.9.3 (pinned `<8.0`), with **vtk** | `cadquery-ocp-novtk` 8.0.1 |
| Installed venv size | **1.3 GB** (vtk 593 MB, OCP 217 MB, casadi 172 MB, scipy 77 MB, matplotlib 23 MB) | 508 MB (OCP 220 MB, scipy 77 MB) |
| Packages / install time | 45 / 20.8 s | 52 / 8.1 s |
| `import` (warm, 3 runs) | 3.3-3.6 s | 2.2-2.6 s |
| `import` (first ever, fresh venv; one run each) | 103-107 s | 43 s |
| Box + dowel hole, volume | 4 319 497.345 175 (exact vs analytic) | identical |
| Bounding box | `[-300,300] × [-200,200] × [-9,9]` | identical |
| Volume across 3 builds | bit-identical | bit-identical |
| Overlap volume (panel ∩ leg) | 28 800 | 28 800 |
| Tessellation (`0.05`, `0.2`) | 278 verts / 264 tris, 32 ms | identical counts, 34 ms |
| Own tessellation → GLB (7 160 B) | identical bytes across 2 processes | identical bytes across 2 processes |
| Native GLB export | `Assembly.export(..., "GLTF")`: mm, y up, one node per **face**, 15 116 B | `export_gltf`: **metres**, y up, one node per face, 28 760 B |
| Wheels (cp311) | macOS arm64/x86_64, manylinux 2.31 aarch64/x86_64 | macOS arm64/x86_64, manylinux 2.28 aarch64/x86_64 |
| License | Apache-2.0 | Apache-2.0 |
| Release cadence | last 2026-06-21 (previous 2026-02-13) | last 2026-12-04 (previous 2026-09-21) |

Re-verified for the chosen library (CadQuery 2.8.0, fresh venv, this change's own contract, `$TMPDIR/cq-spike`): every number the scenarios pin
was reproduced - `2×4×6` box with `rotation_deg [90,0,90]` gives extents `[4, 6, 2]`; `600×18×400` at `[0,9,0]` gives volume `4 320 000` and
bbox `[-300,0,-200]…[300,18,200]`; `100×50×20` at `[10,20,30]` gives `[-40,-5,20]…[60,45,40]`; the rotated `[0,90,0]` box gives volume 48 and bbox
`[7,-2,-1]…[13,2,1]`, `isValid() == True`; overlap of two cubes 50 mm apart is `499 999.999 999 999 94` (**not** exactly `500 000`: scenarios use
a tolerance), touching cubes give exactly `0.0` and distance `0.0`, cubes 105 mm apart give distance `5.0`; `tessellate(0.1, 0.2)` returns
`(list[Vector], list[(i, j, k)])` (24 vertices / 12 triangles for a box, four vertices per face), the triangles' signed volume equals the solid volume
(48 = 48, so the winding is outward), and volume plus tessellation hash are identical across two processes. 435 pair intersections took 0.52 s and 435
distances 0.59 s at 30 parts (the 500 ms-class cost is why pair queries stay O(n²) behind a `shortcut:` note until ~200 parts).

What the choice costs, and how the design absorbs it:
- **Footprint**: a 1.3 GB venv (vtk, casadi and matplotlib are dragged in for CadQuery's viewer/solver) and `cadquery-ocp<8.0`, i.e. the older OCCT. It
  matters for the Docker/Cloud Run image (§21-22) and every `uv sync` / CI run. Do not hand-trim vtk (the `cadquery` metadata requires it); revisit
  the image size when the container is built.
- **Cold first import (103-107 s)** was measured on a freshly written venv inside the sandbox (macOS first-launch checks of ~1 GB of fresh dylibs);
  warm imports are 3.3-3.6 s. It argues for the lazy import (GEOMETRY-001), a worker thread (GEOMETRY-008) and a background warm-up at app start
  (`add-verification-gate` task 5.3) - and makes the warm-up mandatory rather than nice-to-have.
- **Neither native GLB export fits** (one node per face, not per part), so the GLB is written by our own code from our own tessellation
  (`glb.py`, ~60 lines, byte-deterministic, no `trimesh` dependency).
- **Rotation convention** is applied explicitly, not assumed: the adapter rotates the centred solid about the *world* axes through the origin in the
  order Z, then Y, then X (`Shape.rotate((0,0,0), axis, deg)` three times), then translates by `position_mm`. That is the matrix `Rx · Ry · Rz`
  (three.js `XYZ`): the extents of the `[90,0,90]` case are `[4, 6, 2]`, whereas the opposite order gives `[6, 2, 4]` and would silently mismatch
  the viewport. GEOMETRY-002.S3 pins this.

## Modules

- `src/geometry/kernel.py` - `GeometryKernel` protocol, `BuiltModel` protocol, `PartMeasurement`, `Mesh` (pydantic or frozen dataclasses), `GeometryError(part_id, reason)`, `KernelUnavailable`. Imports only `src.domain`.
- `src/geometry/cadquery_kernel.py` - `CadQueryKernel`; `import cadquery` inside `build()`, wrapped to raise `KernelUnavailable`.
- `src/geometry/glb.py` - `export_glb(parts, model) -> bytes` (stdlib `struct`, `json`, `math`); sRGB→linear: `c/12.92` if `c ≤ 0.04045` else `((c+0.055)/1.055)^2.4`.
- `src/api/geometry_routes.py` - `make_geometry_router(store, kernel)`; mounted by `create_app(..., kernel=None)` (additive keyword).
- `src/geometry/__init__.py` re-exports only the port types and errors (no adapter import), which is what makes GEOMETRY-001.S1 true.

## Kernel contract

```
class BuiltModel(Protocol):
    part_ids: list[str]
    def measure(self, part_id: str) -> PartMeasurement: ...          # volume_mm3, bbox_min_mm, bbox_max_mm, is_valid
    def common_volume_mm3(self, a: str, b: str) -> float: ...
    def distance_mm(self, a: str, b: str) -> float: ...
    def mesh(self, part_id: str, tolerance_mm: float = 0.1) -> Mesh: ...   # vertices_mm, triangles
class GeometryKernel(Protocol):
    def build(self, parts: list[Part]) -> BuiltModel: ...            # all-or-nothing; GeometryError(part_id) | KernelUnavailable
```

The adapter builds each box as `cq.Solid.makeBox(x, y, z, pnt=cq.Vector(-x/2, -y/2, -z/2))` (centred at the origin), then `.rotate(O, Z, rz).rotate(O, Y, ry).rotate(O, X, rx).translate(cq.Vector(*position))`
with `O = (0,0,0)` and world axes (y is "up" only by our convention, OCC does not care). `measure()` reads `Volume()`, `BoundingBox()` (an exact, not
enlarged, box for boxes) and `isValid()`; `common_volume_mm3` is `a.intersect(b).Volume()`; `distance_mm` is `a.distance(b)`. `mesh()` uses `shape.tessellate(tolerance_mm, 0.2)`, which returns `(vertices: list[Vector], triangles: list[tuple[int, int, int]])`; winding comes out outward for valid solids
(GEOMETRY-005.S2 verifies it by signed volume, so a library change that flips it fails a test). Touching boxes intersect to an empty shape with
volume 0.0 (verified), so `common_volume_mm3` needs no special case; overlapping cubes give `499 999.999 999 999 94` for an expected `500 000`, so
the scenarios compare with a tolerance (1e-3 mm³ here). Pair queries are O(n²) on purpose (`shortcut:` comment; 435 pairs took 0.52 s;
add a bounding-box prefilter past ~200 parts).

## GLB layout

Non-indexed, flat-shaded: for each triangle write three POSITION vertices and three identical NORMAL vectors (face normal from the winding), so shading
is crisp and the writer needs no vertex merging. Buffer layout is `[part0 positions][part0 normals][part1 positions]…`, each buffer view 4-byte
aligned, accessors with `componentType 5126`, `type VEC3`, POSITION `min`/`max` set. Node `i` has `name = part.id` and `mesh = i`; no node
transform (vertices are already world-placed, metres, y up, matching `partToMesh`'s mm÷1000). Material `i`:
`{pbrMetallicRoughness: {baseColorFactor, metallicFactor: 0, roughnessFactor: 0.85}}`. JSON is serialised with sorted keys and compact separators so
bytes are stable; floats are packed as little-endian float32.

## Endpoint, cache and threading

`model.glb` loads the revision from the store (404 if absent), then `await asyncio.to_thread(build_glb, revision)` where `build_glb` does
`kernel.build → export_glb`. Result cache: `dict[revision_id, bytes]` with insertion-order eviction at 32 entries, guarded by one `asyncio.Lock`
per revision id so concurrent first requests build once. The cache is per process and not persisted (`shortcut:` boxes build in milliseconds; the plan's
"immutable artifact per revision" - BREP/STEP/GLB on disk - arrives with the artifact-store change). Because a revision never changes, the response is
`Cache-Control: immutable`. `KernelUnavailable` → 503 and is not cached. The adapter guards every kernel-touching method with one module-level `threading.Lock` (GEOMETRY-008.S2): OCC objects are independent, but we do not rely on OCCT's global caches being thread-safe, and the model endpoint and the verification gate run in different worker threads.

## Sandbox / untrusted code (noted risk, not designed here)

Everything in this change runs our own deterministic code on schema-validated parts; no agent-generated Python is executed. The plan's custom
generators (§10 level 3) would run arbitrary code inside the process that imports OCP; they need the isolated executor (§10 "Execution sandbox")
and per-call CPU/time/memory limits **before** they exist. Also noted: a stuck OCC call cannot be cancelled from Python, so
`asyncio.wait_for` around a worker thread only abandons the result; hard limits need a subprocess. Out of scope here.

## Follow-ups (not drafted)

1. `add-part-kinds`: `Part.kind` beyond `box` (cylinder, tapered box, rectangular holes/dowel holes), which means MODIFIED `BACKEND-API-001`, the `add_part` tool input
   in `agent-loop`, `NewPart`, and the kernel's dispatch on `kind`.
2. `add-glb-viewport`: the web viewport loads `model.glb` for the current revision (selection by node name = part id, outline, cross-fade); a MODIFIED
   `WEB-FRONTEND-009/010`. Risk to retire first: `GLTFLoader` / `@react-three/test-renderer` in jsdom (same class of risk as slice 1's viewport tests).
3. Persisted geometry artifacts per revision (BREP for truth, STEP for export, GLB for the browser) and the executable generators (§7).

## Risks

- Kernel import cost on first use (mitigated: lazy, thread, warm-up); `cadquery` pulls `vtk`, `casadi`, `scipy`, `matplotlib` and the pinned `cadquery-ocp<8.0` (1.3 GB venv, image size).
- CadQuery is 2.x but its `cadquery-ocp` pin (`<8.0`) can lag OCCT releases; pin `cadquery>=2.8,<3` and let `uv.lock` hold the exact version. The kernel sits behind the port, so replacing it later is one adapter file.
- Float32 in GLB: positions in metres have ~1e-7 relative error; scenario tolerances (1e-6 m) account for it.
