## MODIFIED Requirements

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

## ADDED Requirements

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

### Requirement: GEOMETRY-012 — New kinds and joints export to GLB
`export_glb` SHALL accept cylinders, tapered legs and parts with joints: one node per part named by `part_id`, deterministic bytes for the same input, as GEOMETRY-006 requires for boxes.

#### Scenario: GEOMETRY-012.S1 — A mixed model exports deterministically
- **WHEN** a model of a box, a cylinder, a tapered leg and a jointed part is exported twice
- **THEN** the bytes are identical and the GLB holds four nodes named by the part ids
