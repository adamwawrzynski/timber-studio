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

One part to one placed OCC solid: validate, build a centred box, rotate about the world axes Z then Y then X, translate.

```mermaid
flowchart TD
    S(["_build_solid(cq, part)"]) --> A{"part.kind == box ?"}
    A -- no --> X1["raise GeometryError part.id, unsupported kind"]
    A -- yes --> B{"all numbers finite and min(size_mm) > 0 ?"}
    B -- no --> X2["raise GeometryError part.id, size must be positive and all numbers finite"]
    B -- yes --> C["solid = makeBox(sx, sy, sz) centred on the origin"]
    C --> D["for axis, angle in zip(z y x, reversed rotation_deg): solid.rotate about the world axis"]
    D --> E["return solid.translate(position_mm)"]

    X1 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part (kind cylinder)"| R002[["GEOMETRY-002"]]
    X2 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part (size 0)"| R002
    C -.->|"GEOMETRY-002<br/>Scenario: An unrotated box has the expected volume and bounds"| R002
    D -.->|"GEOMETRY-002<br/>Scenario: Rotation follows three.js XYZ Euler order"| R002
    E -.->|"GEOMETRY-002<br/>Scenario: Position is the box centre"| R002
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
    subgraph MS["mesh"]
        T1(["mesh(part_id, tolerance_mm = 0.1)"]) --> T2["vertices, triangles = solid.tessellate(tolerance_mm, 0.2)"]
        T2 --> T3["return Mesh with tuples of points and index triples"]
    end

    G3 -.->|"GEOMETRY-003<br/>Scenario: Unknown part id"| R003[["GEOMETRY-003"]]
    G3 -.->|"GEOMETRY-004<br/>Scenario: Symmetric, and unknown ids rejected"| R004[["GEOMETRY-004"]]
    M3 -.->|"GEOMETRY-003<br/>Scenario: Measurement of a rotated part"| R003
    M3 -.->|"GEOMETRY-003<br/>Scenario: Identical input gives identical measurements"| R003
    C3 -.->|"GEOMETRY-004<br/>Scenario: Overlapping boxes"| R004
    C3 -.->|"GEOMETRY-004<br/>Scenario: Touching boxes share no volume"| R004
    D3 -.->|"GEOMETRY-004<br/>Scenario: Separated boxes"| R004
    T3 -.->|"GEOMETRY-005<br/>Scenario: A box meshes into twelve triangles inside its bounding box"| R005[["GEOMETRY-005"]]
    T3 -.->|"GEOMETRY-005<br/>Scenario: Mesh orientation matches the solid"| R005
```

## `CadQueryKernel`

Class: `build` imports `cadquery` lazily and builds all parts or none.

```mermaid
flowchart TD
    S(["build(parts)"]) --> L["hold _LOCK"]
    L --> A{"import cadquery succeeds ?"}
    A -- "ImportError" --> X1["raise KernelUnavailable with the exception class name only"]
    A -- yes --> B["solids = empty dict"]
    B --> C{"next part"}
    C -- "no parts left" --> OK["return _BuiltModel(solids), also for an empty list"]
    C -- "part" --> D{"part.id already in solids ?"}
    D -- yes --> X2["raise GeometryError part.id, duplicate part id"]
    D -- no --> E["solids[part.id] = _build_solid(cq, part)"]
    E -- "GeometryError" --> X3["re-raise unchanged"]
    E -- "any other Exception" --> X4["raise GeometryError part.id, kernel failed with the exception class name"]
    E --> C

    X1 -.->|"GEOMETRY-001<br/>Scenario: A missing CAD library surfaces as KernelUnavailable on first use"| R001[["GEOMETRY-001"]]
    X2 -.->|"GEOMETRY-002<br/>Scenario: Duplicate part ids are rejected"| R002[["GEOMETRY-002"]]
    X3 -.->|"GEOMETRY-002<br/>Scenario: An unbuildable part raises GeometryError naming the part"| R002
    OK -.->|"GEOMETRY-002<br/>Scenario: An empty list builds an empty model"| R002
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

Parts plus a built model to deterministic GLB bytes.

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

- `_build_solid` / the non-finite number branch (`NaN` or `inf` in size, position or rotation) shares the S4 error with a non-positive size, but GEOMETRY-002.S4 names only size 0 and `kind="cylinder"`.
- `CadQueryKernel` / `build` wraps any other exception from `_build_solid` as `GeometryError(kernel failed: <class name>)`; no scenario drives that branch.
- `_BuiltModel` / `mesh` with an unknown part id and a non-default `tolerance_mm` have no scenario; GEOMETRY-005 only meshes known boxes at the default tolerance.
- `_BuiltModel` / `common_volume_mm3` and `distance_mm` run per pair with no bounding-box pre-filter (a `shortcut:` comment), so the cost grows with the square of the part count; nothing states or tests a limit.
- `_normal` / the zero-area triangle fallback `(0, 1, 0)` has no scenario.
- `export_glb` / a part whose mesh has no triangles yields accessors with `count: 0` and no `min`/`max`, which is not valid glTF; the spec has no empty-mesh scenario (a box always has twelve triangles).
- `model_glb` / a `GeometryError` raised by `build` is not mapped and becomes a 500, and GEOMETRY-007 only defines 503 for `KernelUnavailable`. Stored revisions are validated on creation, so this is currently unreachable from the API but unspecified.
- `model_glb` / the 32-entry cache bound and its oldest-first eviction (`CACHE_SIZE`) have no scenario; GEOMETRY-007.S4 only checks that one revision is built once.
- `model_glb` / a failed build is never cached (a `KernelUnavailable` is retried on the next request); this is not stated as a requirement.
- `_export_glb` / the comment "the GLB writer lands separately" is stale: `src/geometry/glb.py` exists, and the lazy import now only serves as a test seam.
