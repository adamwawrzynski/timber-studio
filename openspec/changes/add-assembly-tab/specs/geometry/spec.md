## ADDED Requirements

### Requirement: GEOMETRY-014 — The kernel can sweep a part along a line and report what blocks it
`BuiltModel.sweep_blocker(moving, fixed, direction, distances_mm, tolerance_mm3)` SHALL, for each distance in order, shift the solid `moving` by `direction · distance` (`direction` a unit vector) and return `(part_id, distance)` for the first part in `fixed` whose common volume with the shifted solid exceeds `tolerance_mm3`, or `None` when every sampled position is clear. Parts whose bounding boxes do not overlap the shifted one SHALL be skipped without an intersection. Unknown ids raise `GeometryError`. The model itself is not changed.

#### Scenario: GEOMETRY-014.S1 — A free path is clear
- **WHEN** a `100 × 100 × 100` cube is swept `+y` over distances `[1, 100, 500]` with one fixed cube `500 mm` away along `x`
- **THEN** the result is `None`

#### Scenario: GEOMETRY-014.S2 — The first blocking part and distance are returned
- **WHEN** the same cube is swept `+y` over `[1, 100, 500]` and a fixed plank lies across the path so it overlaps the cube only at distance `100`
- **THEN** the result is `("<plank id>", 100)` and a later `measure` of the moving cube is unchanged
