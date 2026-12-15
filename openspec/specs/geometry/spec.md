# geometry Specification

## Purpose
TBD - created by archiving change add-geometry-kernel. Update Purpose after archive.
## Requirements
### Requirement: GEOMETRY-001 — The kernel is a port that is independent of the agent and the HTTP layer and loads lazily
`src/geometry/` SHALL expose a `GeometryKernel` protocol (`build(parts: list[Part]) -> BuiltModel`), the value types `PartMeasurement` and `Mesh`, and the errors `GeometryError` (carries a `part_id`) and `KernelUnavailable`, all importable without the CAD library. Importing `src.geometry` SHALL NOT import `cadquery`, `OCP`, `src.agent` or `src.api`. The adapter `CadQueryKernel` SHALL import `cadquery` only on its first `build` call; if the library cannot be imported that call SHALL raise `KernelUnavailable` (never at import or construction time), so an application without a working kernel still starts.

#### Scenario: GEOMETRY-001.S1 — Importing the package pulls in no CAD library, agent or API code
- **WHEN** a fresh interpreter imports `src.geometry` and then inspects `sys.modules`
- **THEN** neither `cadquery` nor `OCP` nor any `src.agent*` / `src.api*` module is loaded

#### Scenario: GEOMETRY-001.S2 — A missing CAD library surfaces as KernelUnavailable on first use
- **WHEN** `CadQueryKernel()` is constructed while `cadquery` is made unimportable and `build([...])` is then called
- **THEN** construction succeeds and `build` raises `KernelUnavailable`

### Requirement: GEOMETRY-002 — Parts are built as placed solids that match the viewport convention
`GeometryKernel.build(parts)` SHALL create one solid per part. A `box` part SHALL be a box whose edges follow the world axes with extents `size_mm = [x, y, z]`, centred at the origin, then rotated about its centre by `rotation_deg` in three.js `XYZ` Euler order (the rotation matrix is `Rx · Ry · Rz` about the world axes, so the Z rotation acts first), then translated so its centre is `position_mm`; the other kinds are defined by GEOMETRY-010 and are placed the same way. World space SHALL be millimetres, y up. A part of an unsupported `kind`, with a non-finite or non-positive size, or a duplicate part id within one `build` call SHALL raise `GeometryError` carrying the offending part id; `build` SHALL be all-or-nothing. An empty list SHALL build an empty model (and still performs the lazy library import, which makes `build([])` a valid warm-up call).

#### Scenario: GEOMETRY-002.S1 — An unrotated box has the expected volume and bounds
- **WHEN** a part with `size_mm [600, 18, 400]` at `position_mm [0, 9, 0]` is built
- **THEN** its volume is `4 320 000 mm³` and its bounding box is `[-300, 0, -200]` to `[300, 18, 200]` (each within 0.001 mm)

#### Scenario: GEOMETRY-002.S2 — Position is the box centre
- **WHEN** a part with `size_mm [100, 50, 20]` and `position_mm [10, 20, 30]` is built
- **THEN** its bounding box is `[-40, -5, 20]` to `[60, 45, 40]` (each within 0.001 mm)

#### Scenario: GEOMETRY-002.S3 — Rotation follows three.js XYZ Euler order
- **WHEN** a part with `size_mm [2, 4, 6]` and `rotation_deg [90, 0, 90]` is built at the origin
- **THEN** its world bounding-box extents are `[4, 6, 2]` (x, y, z), not the `[6, 2, 4]` that a Rz·Ry·Rx order would give

#### Scenario: GEOMETRY-002.S4 — An unbuildable part raises GeometryError naming the part
- **WHEN** a part with `size_mm [0, 10, 10]` or `kind="sphere"` (constructed without validation) is passed to `build` together with a valid part
- **THEN** `GeometryError` is raised with that part's id and no model is returned

#### Scenario: GEOMETRY-002.S5 — Duplicate part ids are rejected
- **WHEN** two parts with the same id are passed to `build`
- **THEN** `GeometryError` is raised carrying that id

#### Scenario: GEOMETRY-002.S6 — An empty list builds an empty model
- **WHEN** `build([])` is called
- **THEN** it returns a model with no part ids and does not raise

### Requirement: GEOMETRY-003 — Measurements are deterministic and world-space
`BuiltModel.measure(part_id)` SHALL return a `PartMeasurement` with `volume_mm3`, the world-space axis-aligned bounding box `bbox_min_mm` / `bbox_max_mm` (millimetres) and `is_valid` (the kernel's topological validity of the solid). Repeated builds of identical parts SHALL produce exactly equal measurements, in the same and in a fresh process. An unknown part id SHALL raise `GeometryError` carrying that id.

#### Scenario: GEOMETRY-003.S1 — Measurement of a rotated part
- **WHEN** a part with `size_mm [2, 4, 6]`, `rotation_deg [0, 90, 0]` and `position_mm [10, 0, 0]` is measured
- **THEN** `volume_mm3` is 48, the bounding box is `[7, -2, -1]` to `[13, 2, 1]` (each within 0.001 mm) and `is_valid` is true

#### Scenario: GEOMETRY-003.S2 — Identical input gives identical measurements
- **WHEN** the same three parts are built and measured twice in one process, and once more in a separate interpreter
- **THEN** all measurements compare equal (no tolerance)

#### Scenario: GEOMETRY-003.S3 — Unknown part id
- **WHEN** `measure("P-999")` is called on a model that has no such part
- **THEN** `GeometryError` is raised carrying `"P-999"`

### Requirement: GEOMETRY-004 — Pairwise queries report overlap volume and distance
`BuiltModel.common_volume_mm3(a, b)` SHALL return the volume (mm³) of the intersection of two parts' solids, `0` when they only touch or are apart, and the same value for `(a, b)` and `(b, a)`. `BuiltModel.distance_mm(a, b)` SHALL return the minimum distance between the two solids in millimetres, `0` when they touch or overlap. Unknown ids SHALL raise `GeometryError`.

#### Scenario: GEOMETRY-004.S1 — Overlapping boxes
- **WHEN** two `100 × 100 × 100` boxes whose centres are 50 mm apart along x are queried
- **THEN** `common_volume_mm3` is `500 000` (within 0.001 mm³) and `distance_mm` is 0

#### Scenario: GEOMETRY-004.S2 — Touching boxes share no volume
- **WHEN** two `100 × 100 × 100` boxes whose centres are 100 mm apart along x (faces touching) are queried
- **THEN** `common_volume_mm3` is 0 and `distance_mm` is 0

#### Scenario: GEOMETRY-004.S3 — Separated boxes
- **WHEN** two `100 × 100 × 100` boxes whose centres are 105 mm apart along x are queried
- **THEN** `common_volume_mm3` is 0 and `distance_mm` is 5 (within 0.001 mm)

#### Scenario: GEOMETRY-004.S4 — Symmetric, and unknown ids rejected
- **WHEN** the overlapping pair of S1 is queried as `(a, b)` and as `(b, a)`, and a query names an id that is not in the model
- **THEN** both orders return the same volume (equal to each other and within 0.001 mm³ of `500 000`), and the unknown id raises `GeometryError` carrying that id

### Requirement: GEOMETRY-005 — Parts can be tessellated into closed, outward-oriented triangle meshes
`BuiltModel.mesh(part_id, tolerance_mm=0.1)` SHALL return a `Mesh` of world-space vertices (millimetres) and triangles (index triples into the vertex list) approximating the solid within the tolerance. The triangles of a valid solid SHALL be consistently wound with outward normals, so the signed volume computed from the triangles equals the solid's volume (relative error ≤ 1e-6 for boxes).

#### Scenario: GEOMETRY-005.S1 — A box meshes into twelve triangles inside its bounding box
- **WHEN** an unrotated box part is meshed
- **THEN** the mesh has 12 triangles, every index is a valid vertex index and every vertex lies within the part's bounding box (±1e-6 mm)

#### Scenario: GEOMETRY-005.S2 — Mesh orientation matches the solid
- **WHEN** a rotated, translated box is meshed and the signed volume of its triangles is computed
- **THEN** the signed volume is positive and equals `measure(...).volume_mm3` within a relative error of 1e-6

### Requirement: GEOMETRY-006 — GLB export is a deterministic glTF 2.0 binary with one node per part
`src/geometry/glb.py` SHALL provide `export_glb(parts, model) -> bytes` (stdlib only) that writes a glTF 2.0 binary container: the 12-byte header (`glTF`, version 2, total length), a JSON chunk padded with spaces and a BIN chunk padded with zeros, both 4-byte aligned. It SHALL contain one scene, one node and one mesh per part in the order of `parts`, the node named by the part id, flat-shaded triangles (POSITION and NORMAL accessors, non-indexed, POSITION with `min`/`max`) with world-placed vertices in **metres, y up** (millimetres ÷ 1000), and one material per part whose `baseColorFactor` is the part's `#rrggbb` colour converted from sRGB to linear RGB with alpha 1. The same parts SHALL always produce byte-identical output. An empty parts list SHALL produce a valid GLB with one empty scene and no nodes.

#### Scenario: GEOMETRY-006.S1 — Container structure is valid
- **WHEN** the GLB of two parts is parsed with the standard library
- **THEN** the magic is `glTF`, the version is 2, the header length equals the byte length, the chunk types are `JSON` then `BIN`, both chunks are 4-byte aligned, the JSON declares `asset.version = "2.0"`, one scene, and every accessor and buffer view lies inside the BIN chunk

#### Scenario: GEOMETRY-006.S2 — Nodes are named by part id and sized in metres
- **WHEN** parts `P-001` (`size_mm [600, 18, 400]`, position `[0, 9, 0]`) and `P-002` are exported
- **THEN** the scene nodes are named `P-001` and `P-002` in order, and the POSITION accessor `min`/`max` of `P-001` is `[-0.3, 0.0, -0.2]` / `[0.3, 0.018, 0.2]` (each within 1e-6)

#### Scenario: GEOMETRY-006.S3 — Colour is converted to linear RGB
- **WHEN** parts coloured `#ff0000` and `#808080` are exported
- **THEN** their materials' `baseColorFactor` are `[1, 0, 0, 1]` and `[0.21586, 0.21586, 0.21586, 1]` (each within 1e-4)

#### Scenario: GEOMETRY-006.S4 — Output is byte-for-byte deterministic
- **WHEN** the same parts are exported twice in one process and once in a separate interpreter
- **THEN** the three byte strings are identical

#### Scenario: GEOMETRY-006.S5 — An empty design exports an empty scene
- **WHEN** an empty parts list is exported
- **THEN** the result is a valid GLB whose JSON has one scene with no nodes

### Requirement: GEOMETRY-007 — A revision's model is served as an immutable GLB
`GET /api/projects/{id}/revisions/{number}/model.glb` SHALL answer `200` with `Content-Type: model/gltf-binary` and a body equal to `export_glb` of that revision's parts, plus `Cache-Control: public, max-age=31536000, immutable` (a stored revision never changes). It SHALL answer `404 {detail}` for an unknown project or revision number and `503 {detail}` when no kernel is configured or the kernel raises `KernelUnavailable`. The router SHALL be added by `create_app(..., kernel=None)`; the new keyword is optional and every existing behaviour of `create_app` is unchanged. The GLB of a revision SHALL be generated at most once per process (cached by revision id, bounded to 32 entries).

#### Scenario: GEOMETRY-007.S1 — A revision's model is returned
- **WHEN** a project has a revision with two parts and `GET .../revisions/1/model.glb` is requested
- **THEN** the response is 200, has `Content-Type: model/gltf-binary` and the immutable cache header, and its nodes are named by the two part ids

#### Scenario: GEOMETRY-007.S2 — Unknown project or revision
- **WHEN** the endpoint is requested for an unknown project, and for revision 99 of an existing project
- **THEN** both answers are 404 with a `detail`

#### Scenario: GEOMETRY-007.S3 — No usable kernel
- **WHEN** the app is created without a kernel, and again with a kernel whose `build` raises `KernelUnavailable`
- **THEN** the endpoint answers 503 with a `detail` in both cases and the rest of the API (for example `/api/health`) keeps working

#### Scenario: GEOMETRY-007.S4 — The model is generated once per revision
- **WHEN** the same revision's model is requested twice with a counting kernel
- **THEN** both responses are byte-identical and `build` was called once

### Requirement: GEOMETRY-008 — Kernel work never blocks the event loop and is serialised
The model endpoint SHALL run kernel calls (`build`, measurements, tessellation) in a worker thread, so that a slow or first-time kernel import does not stall other requests, SSE streams or run supervision. Because the OCC kernel's thread-safety is not relied upon, `CadQueryKernel` SHALL serialise its calls with one process-wide lock, so a model request and a verification run (`add-verification-gate`) in different threads never execute kernel code at the same time.

#### Scenario: GEOMETRY-008.S1 — Other requests are served while the kernel is busy
- **WHEN** the model endpoint is requested with a kernel whose `build` blocks until released, and `GET /api/health` is requested meanwhile
- **THEN** the health request completes while `build` is still blocked, and the model request completes after the release

#### Scenario: GEOMETRY-008.S2 — Concurrent kernel calls never overlap
- **WHEN** two threads call `CadQueryKernel.build` (and one calls `mesh` on an earlier model) at the same time with an instrumented internal step that records the number of threads inside it
- **THEN** the recorded maximum is 1 and both calls return correct results

### Requirement: GEOMETRY-010 — Cylinders and tapered legs are built by the kernel
A `cylinder` part SHALL be a right circular cylinder with its axis along y, diameter `size_mm[0]` (= `size_mm[2]`) and height `size_mm[1]`, centred at the origin before rotation and translation. A `tapered_leg` part SHALL be a straight loft between a rectangle `size_mm[0] × size_mm[2]` at the top (`+size_mm[1]/2`) and the same rectangle scaled by `taper_ratio` at the bottom, centred before rotation and translation. The `Part` schema already guarantees `size_mm[0] == size_mm[2]` for a cylinder (BACKEND-API-001). The tessellation of a curved part SHALL be a closed, outward-oriented mesh whose signed volume is within 1 % of the solid's volume (GEOMETRY-005's tight tolerance holds for planar kinds only). Pairwise queries (`contact_area_mm2`) SHALL ignore curved faces and compare only planar ones, so a cylinder standing on a plank reports the area of its flat end.

#### Scenario: GEOMETRY-010.S1 — A cylinder has the cylinder volume and bounds
- **WHEN** a cylinder with `size_mm [40, 300, 40]` at `position_mm [0, 150, 0]` is built
- **THEN** its volume is `π · 20² · 300 mm³` (within 0.5 %), its bounding box is `[-20, 0, -20]` to `[20, 300, 20]` (each within 0.01 mm) and its tessellation's signed volume is within 1 % of the solid's volume

#### Scenario: GEOMETRY-010.S2 — A tapered leg narrows towards the floor
- **WHEN** a `tapered_leg` with `size_mm [60, 600, 60]`, `taper_ratio 0.5` at `position_mm [0, 300, 0]` is built
- **THEN** its volume is the frustum volume `600 / 3 · (3600 + 900 + 1800) mm³` (within 0.5 %), its bounding box is `[-30, 0, -30]` to `[30, 600, 30]`, and it is a valid solid

#### Scenario: GEOMETRY-010.S3 — Contact with a curved part ignores the curved faces
- **WHEN** a cylinder `size_mm [40, 300, 40]` stands with its bottom on the top face of a `400 × 20 × 400` plank
- **THEN** `contact_area_mm2` is `π · 20²` (within 1 %) and no error is raised

### Requirement: GEOMETRY-011 — Joints change the geometry of the joined parts
When a part is built, each of its `joints` SHALL be applied to its own solid: a tool solid centred at `position_mm` and `length_mm` long along `axis` (a box `width_mm × thickness_mm`, or `thickness_mm = width_mm` when absent, for the tenon roles; a cylinder of diameter `width_mm` for `hole`). With role `tenon` the part is united with the tool, with `mortise` or `hole` the tool is cut from the part. For axis `x` the `width` runs along y and the `thickness` along z, for axis `y` along x and z, for axis `z` along x and y. A joint whose `with_part` is not in the built list SHALL be ignored by `build` (the verification check reports it). The result SHALL stay a valid solid.

#### Scenario: GEOMETRY-011.S1 — A tenon adds volume to one part and takes it from the other
- **WHEN** a `100 × 100 × 100` post stands on a `300 × 20 × 300` rail (touching) with a tenon joint `20 × 20` wide and `40` long centred on the contact plane (post `tenon`, rail `mortise`)
- **THEN** the post's volume grows by `20 · 20 · 20 mm³`, the rail's volume shrinks by `20 · 20 · 20 mm³`, both stay valid and their common volume is below 1 mm³ (the default interference tolerance)

#### Scenario: GEOMETRY-011.S2 — A dowel bores both parts
- **WHEN** the same two parts are joined by a dowel (`hole` on both) of diameter `10` and length `30`
- **THEN** each part's volume shrinks by `π · 5² · 15 mm³` (within 1 %)

#### Scenario: GEOMETRY-011.S3 — A joint to a missing part is ignored
- **WHEN** a part holding a joint whose `with_part` is not in the list is built alone
- **THEN** its volume equals the joint-free volume and no error is raised

### Requirement: GEOMETRY-013 — Every joint is a solid of the model and a node of the GLB
`build` SHALL keep, besides the part solids, one solid per joint id whose partner is built (the tool of GEOMETRY-011, shared by both parts) and list the ids in `BuiltModel.joint_ids`; `joint_mesh(id)` SHALL tessellate it. A `dovetail` joint (roles `tenon` / `mortise`) uses a tool that widens along `axis` towards the part holding the mortise, from `0.7 · width_mm` at the tail's root to `width_mm` at the far end. `export_glb` SHALL append one node `joint:<id>` per such joint after the part nodes (colour by kind: dowel, screw, tenon, dovetail), deterministically.

#### Scenario: GEOMETRY-013.S1 — A dowel is a solid in the model and a GLB node
- **WHEN** two parts are joined by a dowel of diameter `10` and length `30`
- **THEN** `joint_ids` is `["J-001"]`, its mesh has the volume of that cylinder (within 1 %) and the GLB nodes are the two parts and `joint:J-001`; a joint to a missing part is not in `joint_ids`

#### Scenario: GEOMETRY-013.S2 — A dovetail widens towards its socket
- **WHEN** a post's dovetail (`width_mm 20`, `length_mm 40`) is joined into a rail
- **THEN** the volume taken from the rail is that of the frustum part inside it (7 400 mm³) and the tool is `20 mm` wide at the far end inside the rail

### Requirement: GEOMETRY-012 — New kinds and joints export to GLB
`export_glb` SHALL accept cylinders, tapered legs and parts with joints: one node per part named by `part_id` (then one per joint, GEOMETRY-013), deterministic bytes for the same input, as GEOMETRY-006 requires for boxes.

#### Scenario: GEOMETRY-012.S1 — A mixed model exports deterministically
- **WHEN** a model of a box, a cylinder, a tapered leg and a jointed part is exported twice
- **THEN** the bytes are identical and the GLB holds the four part nodes named by the part ids, then `joint:J-001`
