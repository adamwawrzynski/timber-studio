# geometry — Code Paths

Diagram of `src/geometry/cadquery_kernel.py`, `src/geometry/glb.py` and `src/api/geometry_routes.py`,
annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class.

Not diagrammed (no branching logic): the port in `src/geometry/kernel.py` (`Point`, `GeometryError`, `KernelUnavailable`,
`PartMeasurement`, `Mesh`, the `BuiltModel` and `GeometryKernel` protocols) and the re-exports in `src/geometry/__init__.py`.
`GEOMETRY-001.S1` (importing `src.geometry` pulls in no CAD library, agent or API code) holds by construction: `cadquery` is
imported only inside `CadQueryKernel.build`.

## `_locked`

Decorator on every entry point that touches OCC; one process-wide `threading.Lock`.

```mermaid
flowchart TD
    S(["wrapper(*args, **kwargs)"]) --> A["acquire _LOCK (blocks while another kernel call runs)"]
    A --> B["return fn(*args, **kwargs)"]
    B --> C(["release _LOCK, also when fn raises"])

    A -.->|"GEOMETRY-008<br/>Scenario: Concurrent kernel calls never overlap"| R008[["GEOMETRY-008"]]
```

## `_build_solid`

One part to one placed OCC solid: validate, build a centred box, cylinder or tapered leg, rotate about the world axes Z then Y then X, translate.

```mermaid
flowchart TD
    S(["_build_solid(cq, part)"]) --> A{"part.kind in box, cylinder, tapered_leg ?"}
    A -- no --> X1["raise GeometryError part.id, unsupported kind"]
    A -- yes --> B{"all numbers finite and min(size_mm) > 0 ?"}
    B -- no --> X2["raise GeometryError part.id, size must be positive and all numbers finite"]
    B -- yes --> K{"part.kind ?"}
    K -- cylinder --> C1["makeCylinder radius sx/2, height sy, axis y, centred on the origin (sz ignored)"]
    K -- tapered_leg --> C2["solid = _tapered(cq, sx, sy, sz, part.taper_ratio)"]
    K -- box --> C3["makeBox(sx, sy, sz) centred on the origin"]
    C1 --> D
    C2 --> D
    C3 --> D["for axis, angle in zip(z y x, reversed rotation_deg): solid.rotate about the world axis"]
    D --> E["return solid.translate(position_mm)"]

    X1 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part (kind sphere)"| R002[["GEOMETRY-002"]]
    X2 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part (size 0)"| R002
    C3 -.->|"GEOMETRY-002<br/>Scenario: An unrotated box has the expected volume and bounds"| R002
    D -.->|"GEOMETRY-002<br/>Scenario: Rotation follows three.js XYZ Euler order"| R002
    E -.->|"GEOMETRY-002<br/>Scenario: Position is the box centre"| R002
    C1 -.->|"GEOMETRY-010<br/>Scenario: A cylinder has the cylinder volume and bounds"| R010[["GEOMETRY-010"]]
    C2 -.->|"GEOMETRY-010<br/>Scenario: A tapered leg narrows towards the floor"| R010
```

## `_tapered`

Straight loft for a tapered leg: full section at the top (+y), section scaled by `ratio` at the bottom (-y). Inner `ring` builds one rectangular wire.

```mermaid
flowchart TD
    S(["_tapered(cq, sx, sy, sz, ratio)"]) --> A["bottom = ring(-sy/2, ratio): 4 corners scaled by ratio"]
    A --> B["top = ring(+sy/2, 1.0): 4 corners at full size"]
    B --> C["return cq.Solid.makeLoft([bottom, top], ruled = True)"]

    C -.->|"GEOMETRY-010<br/>Scenario: A tapered leg narrows towards the floor"| R010[["GEOMETRY-010"]]
```

## `_joint_tool`

The solid a joint adds or removes: centred at the joint position, `length_mm` long along its axis.

```mermaid
flowchart TD
    S(["_joint_tool(cq, joint)"]) --> A["axis = unit vector of joint.axis; start = position - axis * length/2"]
    A --> B{"joint.role == hole ?"}
    B -- yes --> C["return makeCylinder diameter width_mm, length_mm, from start along axis"]
    B -- no --> D{"thickness_mm set ?"}
    D -- yes --> E["thickness = thickness_mm"]
    D -- no --> F["thickness = width_mm"]
    E --> G
    F --> G["extent: length on the joint axis, width on the first across axis, thickness on the second (x: y,z / y: x,z / z: x,y)"]
    G --> H["makeBox(extent) translated so its centre sits at position_mm"]

    C -.->|"GEOMETRY-011<br/>Scenario: A dowel bores both parts"| R011[["GEOMETRY-011"]]
    H -.->|"GEOMETRY-011<br/>Scenario: A tenon adds volume to one part and takes it from the other"| R011
```

## `_apply_joints`

Applies every joint of one part to that part's own solid.

```mermaid
flowchart TD
    S(["_apply_joints(cq, solid, part, present)"]) --> A{"next joint"}
    A -- "no joints left" --> Z["return solid"]
    A -- joint --> B{"joint.with_part in present ?"}
    B -- no --> C["skip the joint (joint_validity reports it)"]
    C --> A
    B -- yes --> D["tool = _joint_tool(cq, joint)"]
    D --> E{"joint.role == tenon ?"}
    E -- yes --> F["solid = solid.fuse(tool).clean()"]
    E -- no --> G["solid = solid.cut(tool) (mortise or hole)"]
    F --> A
    G --> A

    C -.->|"GEOMETRY-011<br/>Scenario: A joint to a missing part is ignored"| R011[["GEOMETRY-011"]]
    F -.->|"GEOMETRY-011<br/>Scenario: A tenon adds volume to one part and takes it from the other"| R011
    G -.->|"GEOMETRY-011<br/>Scenario: A dowel bores both parts"| R011
```

## `_BuiltModel`

Class: the built, queryable model. Every query takes the kernel lock via `_locked`.

```mermaid
flowchart TD
    subgraph GET["_get"]
        G1(["_get(part_id)"]) --> G2{"part_id in solids ?"}
        G2 -- no --> G3["raise GeometryError part_id, unknown part id"]
        G2 -- yes --> G4["return the solid"]
    end
    subgraph ME["measure"]
        M1(["measure(part_id)"]) --> M2["solid = _get(part_id)"]
        M2 --> M3["PartMeasurement: Volume, BoundingBox min and max, isValid"]
    end
    subgraph CV["common_volume_mm3"]
        C1(["common_volume_mm3(a, b)"]) --> C2["sa, sb = _get(a), _get(b)"]
        C2 --> C3["return sa.intersect(sb).Volume()"]
    end
    subgraph DI["distance_mm"]
        D1(["distance_mm(a, b)"]) --> D2["sa, sb = _get(a), _get(b)"]
        D2 --> D3["return sa.distance(sb)"]
    end
    subgraph CA["contact_area_mm2"]
        A1(["contact_area_mm2(a, b, tolerance_mm)"]) --> A2["sa, sb = _get(a), _get(b); keep only faces whose geomType is PLANE"]
        A2 --> A3{"next planar face pair"}
        A3 -- "no pairs left" --> A9["return total"]
        A3 -- pair --> A4{"normals parallel (abs dot >= 0.9999) ?"}
        A4 -- no --> A3
        A4 -- yes --> A5{"plane gap <= tolerance_mm ?"}
        A5 -- no --> A3
        A5 -- yes --> A6["total += area of fa intersect fb slid into fa's plane"]
        A6 --> A3
    end
    subgraph MS["mesh"]
        T1(["mesh(part_id, tolerance_mm = 0.1)"]) --> T2["vertices, triangles = solid.tessellate(tolerance_mm, 0.2)"]
        T2 --> T3["return Mesh with tuples of points and index triples"]
    end

    G3 -.->|"GEOMETRY-003<br/>Scenario: Unknown part id"| R003[["GEOMETRY-003"]]
    G3 -.->|"GEOMETRY-004<br/>Scenario: Symmetric, and unknown ids rejected"| R004[["GEOMETRY-004"]]
    M3 -.->|"GEOMETRY-003<br/>Scenario: Measurement of a rotated part"| R003
    M3 -.->|"GEOMETRY-003<br/>Scenario: Identical input gives identical measurements"| R003
    M3 -.->|"GEOMETRY-010<br/>Scenario: A cylinder has the cylinder volume and bounds"| R010[["GEOMETRY-010"]]
    M3 -.->|"GEOMETRY-011<br/>Scenario: A tenon adds volume to one part and takes it from the other"| R011[["GEOMETRY-011"]]
    C3 -.->|"GEOMETRY-004<br/>Scenario: Overlapping boxes"| R004
    C3 -.->|"GEOMETRY-004<br/>Scenario: Touching boxes share no volume"| R004
    D3 -.->|"GEOMETRY-004<br/>Scenario: Separated boxes"| R004
    A2 -.->|"GEOMETRY-010<br/>Scenario: Contact with a curved part ignores the curved faces"| R010
    A6 -.->|"GEOMETRY-010<br/>Scenario: Contact with a curved part ignores the curved faces"| R010
    T3 -.->|"GEOMETRY-005<br/>Scenario: A box meshes into twelve triangles inside its bounding box"| R005[["GEOMETRY-005"]]
    T3 -.->|"GEOMETRY-005<br/>Scenario: Mesh orientation matches the solid"| R005
    T3 -.->|"GEOMETRY-010<br/>Scenario: A cylinder has the cylinder volume and bounds (tessellation within 1 %)"| R010
```

## `CadQueryKernel`

Class: `build` imports `cadquery` lazily, builds every part, then applies joints; all parts or none.

```mermaid
flowchart TD
    S(["build(parts)"]) --> L["hold _LOCK"]
    L --> A{"import cadquery succeeds ?"}
    A -- "ImportError" --> X1["raise KernelUnavailable with the exception class name only"]
    A -- yes --> B["solids = empty dict"]
    B --> C{"next part"}
    C -- "no parts left" --> P["present = set of part ids"]
    C -- "part" --> D{"part.id already in solids ?"}
    D -- yes --> X2["raise GeometryError part.id, duplicate part id"]
    D -- no --> E["solids[part.id] = _build_solid(cq, part)"]
    E -- "GeometryError" --> X3["re-raise unchanged"]
    E -- "any other Exception" --> X4["raise GeometryError part.id, kernel failed with the exception class name"]
    E --> C
    P --> J{"next part"}
    J -- "no parts left" --> OK["return _BuiltModel(solids), also for an empty list"]
    J -- part --> K{"part.joints non-empty ?"}
    K -- no --> J
    K -- yes --> M["solids[part.id] = _apply_joints(cq, solid, part, present)"]
    M -- "any Exception" --> X5["raise GeometryError part.id, joint failed with the exception class name"]
    M --> J

    X1 -.->|"GEOMETRY-001<br/>Scenario: A missing CAD library surfaces as KernelUnavailable on first use"| R001[["GEOMETRY-001"]]
    X2 -.->|"GEOMETRY-002<br/>Scenario: Duplicate part ids are rejected"| R002[["GEOMETRY-002"]]
    X3 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part"| R002
    OK -.->|"GEOMETRY-002<br/>Scenario: An empty list builds an empty model"| R002
    M -.->|"GEOMETRY-011<br/>Scenario: A tenon adds volume to one part and takes it from the other"| R011[["GEOMETRY-011"]]
    L -.->|"GEOMETRY-008<br/>Scenario: Concurrent kernel calls never overlap"| R008[["GEOMETRY-008"]]
```

## `_linear`

sRGB channel (0 to 255) to linear light.

```mermaid
flowchart TD
    S(["_linear(channel)"]) --> A["c = channel / 255"]
    A --> B{"c <= 0.04045 ?"}
    B -- yes --> C["return c / 12.92"]
    B -- no --> D["return ((c + 0.055) / 1.055) ** 2.4"]

    C -.->|"GEOMETRY-006<br/>Scenario: Colour is converted to linear RGB"| R006[["GEOMETRY-006"]]
    D -.->|"GEOMETRY-006<br/>Scenario: Colour is converted to linear RGB"| R006
```

## `_normal`

Flat-shading normal of one triangle.

```mermaid
flowchart TD
    S(["_normal(a, b, c)"]) --> A["n = (b - a) x (c - a)"]
    A --> B{"length of n is 0 ?"}
    B -- no --> C["return n / length"]
    B -- yes --> D["return the fallback normal 0, 1, 0"]

    C -.->|"GEOMETRY-006<br/>Scenario: Container structure is valid (unit normals)"| R006[["GEOMETRY-006"]]
```

## `_chunk`

Pads a GLB chunk payload to a 4-byte boundary and prefixes length and type.

```mermaid
flowchart TD
    S(["_chunk(kind, payload, pad)"]) --> A["payload += pad * (-len(payload) % 4)"]
    A --> B["return length, kind, payload packed little-endian"]

    B -.->|"GEOMETRY-006<br/>Scenario: Container structure is valid"| R006[["GEOMETRY-006"]]
```

## `export_glb`

Parts plus a built model to deterministic GLB bytes. Kind-agnostic: it tessellates whatever `model.mesh` returns (`_BuiltModel.mesh`), so cylinders, tapered legs and jointed parts take the same path as boxes.

```mermaid
flowchart TD
    S(["export_glb(parts, model)"]) --> A{"next part"}
    A -- "part" --> B["mesh = model.mesh(part.id)"]
    B --> C["per triangle: flat normal, positions divided by 1000 (metres)"]
    C --> D["POSITION and NORMAL accessors and buffer views appended to the binary"]
    D --> E{"POSITION data non-empty ?"}
    E -- yes --> F["accessor min and max from the packed floats"]
    E -- no --> G["accessor without min and max"]
    F --> H["mesh, linear baseColorFactor material and node named by part.id"]
    G --> H
    H --> A
    A -- "no parts left" --> I{"any node ?"}
    I -- no --> J["JSON-only document: one scene with no nodes"]
    I -- yes --> K["document with nodes, meshes, materials, accessors, bufferViews, buffers"]
    J --> L["JSON chunk with sorted keys and compact separators"]
    K --> L
    L --> M{"binary non-empty ?"}
    M -- yes --> N["append the BIN chunk"]
    M -- no --> O
    N --> O["return glTF header, version 2, total length, chunks"]

    O -.->|"GEOMETRY-006<br/>Scenario: Container structure is valid"| R006[["GEOMETRY-006"]]
    H -.->|"GEOMETRY-006<br/>Scenario: Nodes are named by part id and sized in metres"| R006
    H -.->|"GEOMETRY-006<br/>Scenario: Colour is converted to linear RGB"| R006
    L -.->|"GEOMETRY-006<br/>Scenario: Output is byte-for-byte deterministic"| R006
    J -.->|"GEOMETRY-006<br/>Scenario: An empty design exports an empty scene"| R006
    B -.->|"GEOMETRY-012<br/>Scenario: A mixed model exports deterministically"| R012[["GEOMETRY-012"]]
    H -.->|"GEOMETRY-012<br/>Scenario: A mixed model exports deterministically (one node per part id)"| R012
    L -.->|"GEOMETRY-012<br/>Scenario: A mixed model exports deterministically (identical bytes)"| R012
```

## `_export_glb`

Seam in the route module so tests can stub the writer; imports `src.geometry.glb` only when called.

```mermaid
flowchart TD
    S(["_export_glb(parts, model)"]) --> A["from src.geometry.glb import export_glb"]
    A --> B["return export_glb(parts, model)"]

    B -.->|"GEOMETRY-007<br/>Scenario: A revision's model is returned"| R007[["GEOMETRY-007"]]
```

## `make_geometry_router`

Builds the router with its own cache and `asyncio.Lock`; one route, `model_glb`, plus the inner `build_glb`.

```mermaid
flowchart TD
    S(["GET /projects/id/revisions/n/model.glb"]) --> A{"project exists ?"}
    A -- no --> X1["404 project not found"]
    A -- yes --> B{"revision exists ?"}
    B -- no --> X2["404 revision not found"]
    B -- yes --> C{"kernel is None ?"}
    C -- yes --> X3["503 no geometry kernel is configured"]
    C -- no --> D["async with lock"]
    D --> E{"revision.id in cache ?"}
    E -- yes --> J
    E -- no --> F["glb = await asyncio.to_thread(build_glb, revision.parts)"]
    F -- "KernelUnavailable" --> X4["503 geometry kernel unavailable, not cached"]
    F -- "GeometryError or any other exception" --> X5["unhandled, becomes a 500"]
    F --> G["cache[revision.id] = glb"]
    G --> H{"len(cache) > 32 ?"}
    H -- yes --> I["popitem(last=False): evict the oldest entry"]
    H -- no --> J
    I --> J["return Response model/gltf-binary with Cache-Control public, immutable"]
    F -.-> BG["build_glb: _export_glb(parts, kernel.build(parts))"]

    X1 -.->|"GEOMETRY-007<br/>Scenario: Unknown project or revision"| R007[["GEOMETRY-007"]]
    X2 -.->|"GEOMETRY-007<br/>Scenario: Unknown project or revision"| R007
    X3 -.->|"GEOMETRY-007<br/>Scenario: No usable kernel"| R007
    X4 -.->|"GEOMETRY-007<br/>Scenario: No usable kernel"| R007
    J -.->|"GEOMETRY-007<br/>Scenario: A revision's model is returned"| R007
    E -.->|"GEOMETRY-007<br/>Scenario: The model is generated once per revision"| R007
    F -.->|"GEOMETRY-008<br/>Scenario: Other requests are served while the kernel is busy"| R008[["GEOMETRY-008"]]
```

## Known gaps

- `_build_solid` / the non-finite number branch (`NaN` or `inf` in size, position or rotation) shares the S4 error with a non-positive size, but GEOMETRY-002.S4 names only size 0 and `kind="sphere"`.
- `_build_solid` / for a `cylinder` the kernel uses `size_mm[0]` as the diameter and silently ignores `size_mm[2]`; it relies on the `Part` schema (x == z) and GEOMETRY-010 has no scenario for a mismatch reaching the kernel.
- `_build_solid` / the `taper_ratio` is used as is for a `tapered_leg`; the schema bounds it to 0.1..1.0 but no scenario covers the kernel's behaviour at the bounds (1.0 gives a plain prism, 0.1 a very thin bottom).
- `_build_solid` / rotation of a cylinder or tapered leg (GEOMETRY-002 says "placed the same way") has no scenario; only boxes are rotated in tests.
- `_joint_tool` / the `joint.kind` (`tenon`, `dowel`, `screw`) is never read, only `role` and `axis`; a `screw` or a `dowel` with a tenon role is built as a box, and nothing states or tests this.
- `_joint_tool` / the default `thickness_mm = width_mm` when `thickness_mm` is absent and the axis-to-across mapping for axes `x` and `z` have no scenario (S1 and S2 use one axis only).
- `_apply_joints` / the `mortise` role is distinct from `hole` in the spec but both take the same `cut` branch; S1 covers mortise as a box cut and S2 only hole, and no scenario checks a tenon whose tool lies partly outside the part.
- `_apply_joints` / joints are applied one by one in list order against the already-modified solid, so overlapping joints on one part interact; no scenario covers more than one joint per part.
- `CadQueryKernel` / `build` wraps any other exception from `_build_solid` as `GeometryError(kernel failed: <class name>)`, and any exception from `_apply_joints` as `GeometryError(joint failed: <class name>)`; no scenario drives either branch.
- `CadQueryKernel` / joints are applied in a second pass after all solids exist, but `with_part` only checks presence in the list; a joint whose tool does not actually meet the partner part is not detected by `build` (left to the verification check).
- `_BuiltModel` / `mesh` with an unknown part id and a non-default `tolerance_mm` have no scenario; GEOMETRY-005 only meshes known boxes at the default tolerance.
- `_BuiltModel` / `contact_area_mm2` is not stated in GEOMETRY-004 or any requirement except the curved-face clause of GEOMETRY-010; its parallel-normal threshold (0.9999), the plane-gap tolerance rule and the summing across several face pairs have no scenario for planar boxes.
- `_BuiltModel` / `common_volume_mm3`, `distance_mm` and `contact_area_mm2` run per pair with no bounding-box pre-filter (a `shortcut:` comment), so the cost grows with the square of the part count (and `contact_area_mm2` with the product of face counts); nothing states or tests a limit.
- `_normal` / the zero-area triangle fallback `(0, 1, 0)` has no scenario.
- `export_glb` / a part whose mesh has no triangles yields accessors with `count: 0` and no `min`/`max`, which is not valid glTF; the spec has no empty-mesh scenario (a box always has twelve triangles).
- `export_glb` / flat per-triangle normals on a curved part (cylinder side, tapered loft) give a faceted look; GEOMETRY-012 only requires node names and determinism, not shading quality.
- `model_glb` / a `GeometryError` raised by `build` is not mapped and becomes a 500, and GEOMETRY-007 only defines 503 for `KernelUnavailable`. Stored revisions are validated on creation, but a joint-induced `joint failed` error is now a reachable `GeometryError` source, so this is unspecified rather than unreachable.
- `model_glb` / the 32-entry cache bound and its oldest-first eviction (`CACHE_SIZE`) have no scenario; GEOMETRY-007.S4 only checks that one revision is built once.
- `model_glb` / a failed build is never cached (a `KernelUnavailable` is retried on the next request); this is not stated as a requirement.
- `_export_glb` / the comment "the GLB writer lands separately" is stale: `src/geometry/glb.py` exists, and the lazy import now only serves as a test seam.
