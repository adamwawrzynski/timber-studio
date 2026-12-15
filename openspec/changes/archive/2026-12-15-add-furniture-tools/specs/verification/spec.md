## MODIFIED Requirements

### Requirement: VERIFY-006 — Checks that are not implemented yet are listed as NOT_EVALUATED
Every report SHALL end with the non-required check `structural_analysis` with status `NOT_EVALUATED` and the message "no analysis exists yet", so that a `PASS` verdict never implies it was checked. `external_dimensions` SHALL be `NOT_EVALUATED` (non-required, message "no dimension requirements are recorded yet") whenever `VerifyConfig.dimension_targets` is empty (VERIFY-016). The order of all checks in a report SHALL be: `schema_validity`, `geometry_validity`, `part_interference`, `connectivity`, `joint_validity`, `external_dimensions`, `stock_fit`, `tool_access`, `structural_analysis`. When `schema_validity` fails, `geometry_validity`, `part_interference`, `connectivity`, `joint_validity`, `external_dimensions`, `stock_fit` and `tool_access` SHALL all be `NOT_EVALUATED` with a message naming `schema_validity` (this extends the kernel-check blocking of VERIFY-003 to the checks added by VERIFY-013..016).

#### Scenario: VERIFY-006.S1 — Unevaluated areas are visible
- **WHEN** a valid design without joints and without dimension targets is verified
- **THEN** the report holds the nine checks in the stated order, `external_dimensions` and `structural_analysis` are `NOT_EVALUATED` with `required` false, `joint_validity` is `PASS`, and the verdict is `PASS`

## ADDED Requirements

### Requirement: VERIFY-013 — joint_validity checks every declared joint
Unless blocked by a failing `schema_validity` (VERIFY-006), the required check `joint_validity` SHALL be `PASS` with the message "no joints are modelled" when no part has a joint, and otherwise evaluate each joint id once, against a build of the same parts without joints (so the bounding boxes are the parts' own): the partner part exists and differs from the part; the partner holds a mirror joint with the same id and `kind` that names the part back; the two parts touch (`distance_mm ≤ contact_tolerance_mm`); `position_mm` lies inside both bounding boxes (within the contact tolerance); half of `length_mm` is at most the extent of each part along `axis`; and `max(width_mm, thickness_mm or width_mm)` is at most the smaller of the two other extents of each part. A failing joint SHALL make the check `FAIL` with `part_ids` of both parts and `details.joints` listing `{joint_id, rule}`; the message SHALL name the first failing joint id and its rule.

#### Scenario: VERIFY-013.S1 — No joints is a vacuous pass, a valid joint passes
- **WHEN** a design without joints and a design with a valid tenon between a post and a rail are verified with the real kernel
- **THEN** `joint_validity` is `PASS` in both, with the message "no joints are modelled" in the first

#### Scenario: VERIFY-013.S2 — Broken joints fail with the rule that broke
- **WHEN** joints are verified whose partner is missing, whose mirror is missing, whose parts are 50 mm apart, whose length is longer than twice the part extent, and whose width exceeds the part's cross-section
- **THEN** each design gets `joint_validity` `FAIL` with the failing joint id in `details.joints` and a different `rule` (`partner_missing`, `mirror_missing`, `not_touching`, `too_long`, `too_wide`), and the verdict is `REPAIR`

### Requirement: VERIFY-014 — stock_fit warns about parts that do not fit standard stock
The non-required check `stock_fit` SHALL compare the sorted `size_mm` of every part (largest to smallest) with `VerifyConfig.stock_max_length_mm` (2440), `stock_max_width_mm` (1220) and `stock_max_thickness_mm` (100) and be `PASS` when all fit. Otherwise it SHALL be `WARNING` (never `FAIL`: a glue-up or special order is a legitimate answer), with `part_ids` of the offenders and a message that names the first one and the limit it exceeds. It needs no kernel, but is `NOT_EVALUATED` when `schema_validity` fails (VERIFY-006).

#### Scenario: VERIFY-014.S1 — Ordinary parts fit
- **WHEN** parts `1200 × 25 × 600`, `720 × 45 × 45` and a `cylinder 40 × 300 × 40` are checked
- **THEN** `stock_fit` is `PASS`

#### Scenario: VERIFY-014.S2 — An oversized part warns, the verdict is not blocked
- **WHEN** a part `3000 × 25 × 300` and a part `400 × 150 × 150` are checked next to otherwise passing checks
- **THEN** `stock_fit` is `WARNING` with both ids, the message names the 2440 mm limit, and the verdict stays `PASS`

### Requirement: VERIFY-015 — tool_access warns about parts and joints that need more than hand tools
The non-required check `tool_access` SHALL assume a hand saw, plane, chisel, drill and bits up to `VerifyConfig.max_drill_mm` (25) and be `PASS` when nothing needs more. It SHALL be `WARNING` for: a part rotated about any axis by an angle that is not a multiple of 90° (compound or angled cuts), a `cylinder` part (needs turning or shaping), and a `dowel` or `screw` joint whose `width_mm` exceeds the drill limit. `part_ids` SHALL list the parts involved, `details.reasons` one `{id, reason}` per finding with the reasons `angled_cut`, `turned_part` and `drill_too_large`, and the message SHALL state the tool assumption.

#### Scenario: VERIFY-015.S1 — A rectilinear design passes
- **WHEN** boxes rotated by 0° and 90° with a tenon joint are checked
- **THEN** `tool_access` is `PASS` and its message states the hand-tool assumption

#### Scenario: VERIFY-015.S2 — Angled, turned and oversized-bore parts warn
- **WHEN** a box rotated 30°, a cylinder, and a dowel joint of width 30 are checked
- **THEN** `tool_access` is `WARNING`, `details.reasons` holds `angled_cut`, `turned_part` and `drill_too_large`, and the verdict stays `PASS`

### Requirement: VERIFY-016 — external_dimensions evaluates dimension targets
`VerifyConfig.dimension_targets` SHALL be a list of `DimensionTarget` (`axis` in `x`, `y`, `z`; optional `min_mm`, optional `max_mm`; at least one bound) over the overall extent of the design (union of part bounding boxes). With no targets `external_dimensions` is `NOT_EVALUATED` (VERIFY-006). With targets it SHALL be a required check: `PASS` when every target holds, otherwise `FAIL` with `details.misses` listing `{axis, actual_mm, min_mm, max_mm}` and the message naming the first miss; no requirement entity is read or created by this change.

#### Scenario: VERIFY-016.S1 — No targets, nothing claimed
- **WHEN** a design is verified with the default configuration
- **THEN** `external_dimensions` is `NOT_EVALUATED`, non-required, with the reason "no dimension requirements are recorded yet"

#### Scenario: VERIFY-016.S2 — Targets that hold pass
- **WHEN** a design 600 mm wide, 720 mm high and 400 mm deep is verified with targets `y ∈ [700, 760]` and `x ≤ 650`
- **THEN** `external_dimensions` is `PASS` and required

#### Scenario: VERIFY-016.S3 — A missed target demands repair
- **WHEN** the same design is verified with the target `y ≥ 800`
- **THEN** `external_dimensions` is `FAIL` with `details.misses[0].actual_mm` equal to 720 and the verdict is `REPAIR`
