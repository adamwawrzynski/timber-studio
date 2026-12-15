"""Checks added by add-furniture-tools: joints, fastening, stock sizes, hand-tool access, overall dimensions (VERIFY-013..017)."""

from itertools import combinations

from src.domain.models import Joint, Part
from src.geometry.kernel import BuiltModel, GeometryKernel
from src.verify.checks import (
    DIMENSIONS,
    FASTENING,
    JOINTS,
    STOCK,
    TOOLS,
    result,
    supports,
)
from src.verify.models import CheckResult, CheckStatus, VerifyConfig

_AXIS = {"x": 0, "y": 1, "z": 2}


def _extents(model: BuiltModel, part_id: str) -> tuple[list[float], list[float]]:
    m = model.measure(part_id)
    return list(m.bbox_min_mm), list(m.bbox_max_mm)


def _joint_rule(
    plain: BuiltModel,
    by_id: dict[str, Part],
    part: Part,
    joint: Joint,
    cfg: VerifyConfig,
) -> str | None:
    partner = by_id.get(joint.with_part)
    if partner is None or partner.id == part.id:
        return "partner_missing"
    if not any(
        m.id == joint.id and m.kind == joint.kind and m.with_part == part.id
        for m in partner.joints
    ):
        return "mirror_missing"
    if plain.distance_mm(part.id, partner.id) > cfg.contact_tolerance_mm:
        return "not_touching"
    axis = _AXIS[joint.axis]
    across = [i for i in range(3) if i != axis]
    section = (
        joint.width_mm
        if joint.role == "hole"
        else max(joint.width_mm, joint.thickness_mm or joint.width_mm)
    )
    for p in (part, partner):
        lo, hi = _extents(plain, p.id)
        tol = cfg.contact_tolerance_mm
        if any(
            not lo[i] - tol <= joint.position_mm[i] <= hi[i] + tol for i in range(3)
        ):
            return "off_part"
        if joint.length_mm / 2 > hi[axis] - lo[axis]:
            return "too_long"
        if section > min(hi[i] - lo[i] for i in across):
            return "too_wide"
    return None


def joint_validity(
    kernel: GeometryKernel, parts: list[Part], cfg: VerifyConfig
) -> CheckResult:
    if not any(p.joints for p in parts):
        return result(JOINTS, CheckStatus.PASS, "no joints are modelled")
    # a joint-free build: cutting or adding joint solids changes the bounding boxes the rules rely on
    plain = kernel.build([p.model_copy(update={"joints": []}) for p in parts])
    by_id = {p.id: p for p in parts}
    seen: set[str] = set()
    failures: list[dict[str, str]] = []
    involved: list[str] = []
    for part in parts:
        for joint in part.joints:
            if joint.id in seen:
                continue
            seen.add(joint.id)
            if rule := _joint_rule(plain, by_id, part, joint, cfg):
                failures.append({"joint_id": joint.id, "rule": rule})
                involved += [
                    i
                    for i in (part.id, joint.with_part)
                    if i in by_id and i not in involved
                ]
    if not failures:
        return result(JOINTS, CheckStatus.PASS, f"{len(seen)} joints are valid")
    first = failures[0]
    return result(
        JOINTS,
        CheckStatus.FAIL,
        f"joint {first['joint_id']}: {first['rule']}",
        involved,
        {"joints": failures},
    )


def fastening(model: BuiltModel, parts: list[Part], cfg: VerifyConfig) -> CheckResult:
    """Parts that touch must be joined (screw, dowel, glued dowel, tenon, dovetail), and every joint must be in the model."""
    joined = {frozenset((p.id, j.with_part)) for p in parts for j in p.joints}
    loose = [
        {"a": a.id, "b": b.id}
        for a, b in combinations(parts, 2)
        if frozenset((a.id, b.id)) not in joined and supports(model, a, b, cfg)
    ]
    absent = sorted(
        {j.id for p in parts for j in p.joints if j.id not in model.joint_ids}
    )
    if not loose and not absent:
        return result(
            FASTENING, CheckStatus.PASS, "every touching pair is fastened by a joint"
        )
    involved = list(
        dict.fromkeys(
            [i for pair in loose for i in pair.values()]
            + [p.id for p in parts if any(j.id in absent for j in p.joints)]
        )
    )
    message = (
        f"{loose[0]['a']} and {loose[0]['b']} touch but are not fastened"
        if loose
        else f"joint {absent[0]} is missing from the 3D model"
    )
    return result(
        FASTENING,
        CheckStatus.FAIL,
        message,
        involved,
        {"unfastened": loose, "not_in_model": absent},
    )


def stock_fit(parts: list[Part], cfg: VerifyConfig) -> CheckResult:
    limits = (
        cfg.stock_max_length_mm,
        cfg.stock_max_width_mm,
        cfg.stock_max_thickness_mm,
    )
    names = ("length", "width", "thickness")
    offenders: list[str] = []
    first = ""
    for part in parts:
        for size, limit, name in zip(
            sorted(part.size_mm, reverse=True), limits, names, strict=True
        ):
            if size > limit:
                offenders.append(part.id)
                first = (
                    first
                    or f"{part.id} {name} {size:g} mm exceeds the {limit:g} mm stock limit"
                )
                break
    if not offenders:
        return result(
            STOCK, CheckStatus.PASS, "every part fits standard stock", required=False
        )
    return result(
        STOCK,
        CheckStatus.WARNING,
        f"{first} (needs a glue-up or special order)",
        offenders,
        required=False,
    )


def tool_access(parts: list[Part], cfg: VerifyConfig) -> CheckResult:
    assumption = f"assumes a hand saw, plane, chisel and drill with bits up to {cfg.max_drill_mm:g} mm"
    reasons: list[dict[str, str]] = []
    for part in parts:
        if any(abs(a - 90 * round(a / 90)) > 1e-6 for a in part.rotation_deg):
            reasons.append({"id": part.id, "reason": "angled_cut"})
        if part.kind == "cylinder":
            reasons.append({"id": part.id, "reason": "turned_part"})
        for joint in part.joints:
            if joint.kind in ("dowel", "screw") and joint.width_mm > cfg.max_drill_mm:
                reasons.append({"id": part.id, "reason": "drill_too_large"})
    if not reasons:
        return result(
            TOOLS,
            CheckStatus.PASS,
            f"no part or joint needs more ({assumption})",
            required=False,
        )
    ids = list(dict.fromkeys(r["id"] for r in reasons))
    return result(
        TOOLS,
        CheckStatus.WARNING,
        f"{ids[0]}: {reasons[0]['reason']} ({assumption})",
        ids,
        {"reasons": reasons},
        required=False,
    )


def external_dimensions(
    model: BuiltModel, parts: list[Part], cfg: VerifyConfig
) -> CheckResult:
    if not cfg.dimension_targets:
        return result(
            DIMENSIONS,
            CheckStatus.NOT_EVALUATED,
            "no dimension requirements are recorded yet",
            required=False,
        )
    boxes = [_extents(model, p.id) for p in parts]
    misses: list[dict[str, float | str | None]] = []
    for target in cfg.dimension_targets:
        i = _AXIS[target.axis]
        actual = max(hi[i] for _, hi in boxes) - min(lo[i] for lo, _ in boxes)
        if (target.min_mm is not None and actual < target.min_mm) or (
            target.max_mm is not None and actual > target.max_mm
        ):
            misses.append(
                {
                    "axis": target.axis,
                    "actual_mm": actual,
                    "min_mm": target.min_mm,
                    "max_mm": target.max_mm,
                }
            )
    if not misses:
        return result(
            DIMENSIONS, CheckStatus.PASS, "the overall size meets every target"
        )
    m = misses[0]
    return result(
        DIMENSIONS,
        CheckStatus.FAIL,
        f"{m['axis']} extent is {m['actual_mm']:.0f} mm, outside the target",
        details={"misses": misses},
    )
