"""Deterministic checks over a revision's parts (VERIFY-003..006). Imports only the domain, the kernel port and the stdlib."""

import math
from collections.abc import Callable
from itertools import combinations

from src.domain.models import Part
from src.geometry.kernel import BuiltModel, GeometryError
from src.verify.models import CheckResult, CheckStatus, VerifyConfig

SCHEMA = "schema_validity"
GEOMETRY = "geometry_validity"
INTERFERENCE = "part_interference"
CONNECTIVITY = "connectivity"
JOINTS = "joint_validity"
FASTENING = "fastening"
DIMENSIONS = "external_dimensions"
STOCK = "stock_fit"
TOOLS = "tool_access"
KERNEL_CHECKS = (GEOMETRY, INTERFERENCE, CONNECTIVITY, JOINTS, FASTENING, DIMENSIONS)
PURE_CHECKS = (STOCK, TOOLS)  # need no kernel, only the part data

# Non-required areas with no data yet (VERIFY-006); the reason keeps a PASS from claiming more than was checked.
PLACEHOLDERS = (("structural_analysis", "no analysis exists yet"),)


def result(
    check_id: str,
    status: CheckStatus,
    message: str,
    part_ids: list[str] | None = None,
    details: dict | None = None,
    required: bool = True,
) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        status=status,
        required=required,
        message=message,
        part_ids=part_ids or [],
        details=details or {},
    )


def not_evaluated(check_id: str, blocker: str, required: bool = True) -> CheckResult:
    return result(
        check_id, CheckStatus.NOT_EVALUATED, f"blocked by {blocker}", required=required
    )


def placeholders() -> list[CheckResult]:
    return [
        result(cid, CheckStatus.NOT_EVALUATED, why, required=False)
        for cid, why in PLACEHOLDERS
    ]


def schema_validity(parts: list[Part]) -> CheckResult:
    """Re-validate the stored data instead of trusting it was validated on the way in."""
    if not parts:
        return result(SCHEMA, CheckStatus.FAIL, "the design has no parts")
    invalid, seen, dupes = [], set(), []
    for p in parts:
        try:
            Part.model_validate(p.model_dump())
        except ValueError:
            invalid.append(p.id)
        if p.id in seen and p.id not in dupes:
            dupes.append(p.id)
        seen.add(p.id)
    if not invalid and not dupes:
        return result(SCHEMA, CheckStatus.PASS, f"{len(parts)} parts are well-formed")
    said = [f"invalid: {', '.join(invalid)}"] * bool(invalid) + [
        f"duplicate ids: {', '.join(dupes)}"
    ] * bool(dupes)
    return result(
        SCHEMA,
        CheckStatus.FAIL,
        "; ".join(said),
        [*invalid, *(d for d in dupes if d not in invalid)],
    )


def geometry_validity(model: BuiltModel, parts: list[Part]) -> CheckResult:
    bad = []
    try:
        for p in parts:
            m = model.measure(p.id)
            if not m.is_valid or m.volume_mm3 <= 0:
                bad.append(p.id)
    except GeometryError as e:
        return result(
            GEOMETRY,
            CheckStatus.FAIL,
            f"{e.part_id} could not be measured",
            [e.part_id],
        )
    if bad:
        return result(
            GEOMETRY, CheckStatus.FAIL, f"invalid solids: {', '.join(bad)}", bad
        )
    return result(GEOMETRY, CheckStatus.PASS, "every part is a valid solid")


def part_interference(
    model: BuiltModel, parts: list[Part], cfg: VerifyConfig
) -> CheckResult:
    # shortcut: O(n^2) pair loop (435 pairs = 0.5 s), upgrade to a bbox broad phase past ~50 parts
    pairs = []
    for a, b in combinations(parts, 2):
        volume = model.common_volume_mm3(a.id, b.id)
        if volume > cfg.interference_tolerance_mm3:
            pairs.append({"a": a.id, "b": b.id, "volume_mm3": volume})
    if not pairs:
        return result(INTERFERENCE, CheckStatus.PASS, "no forbidden overlap")
    involved = {i for p in pairs for i in (p["a"], p["b"])}
    first = pairs[0]
    return result(
        INTERFERENCE,
        CheckStatus.FAIL,
        f"{first['b']} overlaps {first['a']} by {first['volume_mm3']:.0f} mm3",
        [p.id for p in parts if p.id in involved],
        {"pairs": pairs},
    )


def supports(model: BuiltModel, pa: Part, pb: Part, cfg: VerifyConfig) -> bool:
    """Parts hold each other only through real overlap or a face contact of at least min_contact_area_mm2."""
    a, b = pa.id, pb.id
    # a cylinder (a dowel) rests on its whole end face, which may be smaller than the generic threshold
    ends = [
        0.9 * math.pi * (p.size_mm[0] / 2) ** 2
        for p in (pa, pb)
        if p.kind == "cylinder"
    ]
    needed = min([cfg.min_contact_area_mm2, *ends])
    if model.common_volume_mm3(a, b) > cfg.interference_tolerance_mm3:
        return True  # reported by part_interference; not additionally "floating"
    return (
        model.distance_mm(a, b) <= cfg.contact_tolerance_mm
        and model.contact_area_mm2(a, b, cfg.contact_tolerance_mm) >= needed
    )


def connectivity(
    model: BuiltModel, parts: list[Part], cfg: VerifyConfig
) -> CheckResult:
    root = {p.id: p.id for p in parts}

    def find(x: str) -> str:
        while root[x] != x:
            root[x] = root[root[x]]
            x = root[x]
        return x

    for a, b in combinations(parts, 2):
        if supports(model, a, b, cfg):
            root[find(a.id)] = find(b.id)
    groups: dict[str, list[str]] = {}
    for p in parts:
        groups.setdefault(find(p.id), []).append(p.id)
    components = sorted(
        (sorted(g) for g in groups.values()), key=lambda g: (-len(g), g[0])
    )
    if len(components) == 1:
        return result(CONNECTIVITY, CheckStatus.PASS, "all parts are connected")
    floating = sorted(i for c in components[1:] for i in c)
    return result(
        CONNECTIVITY,
        CheckStatus.FAIL,
        f"floating parts: {', '.join(floating)}",
        floating,
        {"components": components},
    )


def contained(
    check_id: str, run: Callable[[], CheckResult], unavailable: type[Exception]
) -> CheckResult:
    """Run one check; a crash becomes INCONCLUSIVE with only the exception class name (never its text)."""
    try:
        return run()
    except unavailable:
        return result(check_id, CheckStatus.INCONCLUSIVE, "geometry kernel unavailable")
    except Exception as e:  # noqa: BLE001 - a crashing check is contained; only its class name leaves
        return result(check_id, CheckStatus.INCONCLUSIVE, type(e).__name__)
