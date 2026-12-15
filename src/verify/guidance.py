"""Static repair guidance for failing checks: what the failure usually means and which tools fix it.

Pure text keyed by check id (and, for joint_validity, by rule). No geometry and no model output is
interpolated, so the feedback stays deterministic and carries nothing a model could have injected.
"""

from collections.abc import Iterable

from src.verify.models import CheckResult

_JOINT_MENU = (
    "Material must never overlap, so every connection has to be designed, not just placed:\n"
    "  - tenon: add_joint kind=tenon - a tenon is added to part_id and a matching mortise is cut in with_part, "
    "so the two fit without overlapping. Best for legs into a top/rail, rails into legs.\n"
    "  - dowels: add_joint kind=dowel - a hole is bored in BOTH parts (diameter = width_mm, length_mm = total "
    "depth, half in each part). Use two or more dowels (separate add_joint calls, spaced apart) so the parts "
    "cannot twist.\n"
    "  - screws: add_joint kind=screw - a pilot hole through both parts; for hidden or quick connections.\n"
    "  - dovetail: add_joint kind=dovetail - like a tenon but it widens, so the joint cannot be pulled apart; "
    "for drawers, carcass corners and anywhere that is pulled.\n"
    "  - glue=true on a dowel, tenon or dovetail adds glue (dowel + glue is the strong, standard choice). The "
    "dowel, screw or tenon itself is added to the 3D model automatically.\n"
    "In all cases the parts first have to touch face to face (no overlap, gap <= 0.5 mm); the joint goes on "
    "that contact plane."
)

_INTERFERENCE = (
    "part_interference means two parts occupy the same space. Typical causes and fixes:\n"
    "1. A part was placed or resized so it sinks into its neighbour (e.g. a leg running up through the top, "
    "a rail inside a leg). Fix: move_part so the facing surfaces just touch - for parts stacked along one axis "
    "the centre distance on that axis is (size_a + size_b) / 2. Do not leave a deliberate overlap to 'join' them.\n"
    "2. A leg/rail was meant to be embedded. Embedding is done with a joint, not with overlap: shorten the part "
    "so it ends at the other part's surface, then add_joint (tenon into mortise, or dowels). The tenon length_mm "
    "is split half into each part.\n"
    "3. resize_part keeps the part's centre, so growing a part pushes ALL its faces outwards (into neighbours). "
    "After a resize, re-check every neighbour and move_part where needed.\n"
    "4. Duplicated parts (duplicate_part) with a too-small offset_mm overlap each other: the offset must be at "
    "least the part's size along that axis.\n"
    "5. Parts that look fine but overlap by a small volume are usually off by a few mm: compare the reported "
    "volume with the part sizes and shift by the penetration depth.\n"
    "Order of work: first remove all overlaps with move_part/resize_part, then add joints on the contact planes."
)

_JOINT_RULES = {
    "partner_missing": (
        "joint references a part that does not exist (or points at its own part). The partner was probably "
        "removed. Re-create the connection with add_joint between two existing, different parts."
    ),
    "mirror_missing": (
        "the joint is stored on only one of the two parts. A joint must exist on both parts with the same id "
        "and kind. Re-create it with add_joint (it writes both sides at once) instead of editing one side."
    ),
    "not_touching": (
        "the joined parts are more than 0.5 mm apart. Typical causes: the parts were moved or resized after the "
        "joint was added (resize_part keeps the centre, so faces shift; joint positions are absolute and do NOT "
        "follow move_part), or the design never put them face to face. Fix: move_part so the faces touch "
        "(centre distance = (size_a + size_b) / 2 on the contact axis), then re-add the joint at the new contact "
        "centre. Do not close the gap by overlapping the parts - that causes part_interference."
    ),
    "off_part": (
        "position_mm lies outside one of the two parts. It must be the joint centre on the contact plane, "
        "inside both parts' extents. Usually the parts moved after the joint was created: recompute the centre "
        "of the contact face and re-create the joint there."
    ),
    "too_long": (
        "length_mm / 2 is longer than a part's extent along the joint axis, so the tenon/hole would run "
        "through the whole part. Use a shorter length_mm (about 2/3 of the thinner part's depth is typical, "
        "e.g. a 20 mm top takes at most a ~25 mm total joint) or choose a different axis."
    ),
    "too_wide": (
        "the tenon width/thickness or the dowel/screw diameter is larger than the narrowest cross-section of "
        "one of the parts. Reduce width_mm/thickness_mm (keep at least ~5 mm of material around a tenon or hole), "
        "or use several small dowels instead of one big tenon."
    ),
}

_OTHER = {
    "fastening": (
        "parts that touch must be fastened to each other, and every joint must exist in the 3D model. Call "
        "add_joint for each pair named in details.unfastened: screws or two or more dowels (glue=true for "
        "strength), a tenon, or a dovetail. Use more than one dowel or screw per pair so the parts cannot twist."
    ),
    "schema_validity": (
        "a part is malformed or ids are duplicated. Every part needs a unique id, positive sizes, a #rrggbb "
        "colour and a valid kind. Fix the named parts with the edit tools; an empty design needs add_part first."
    ),
    "geometry_validity": (
        "a part is not a valid solid (zero volume or the kernel could not build it), often from a size that "
        "is 0 or a joint larger than its part. Resize the named parts to sensible positive dimensions and "
        "check their joints (too_long/too_wide)."
    ),
    "connectivity": (
        "some parts float: they do not overlap or touch anything with at least 100 mm2 of face contact (edge or "
        "corner contact does not count). Move each floating part so a whole face rests on a neighbour (centre "
        "distance = (size_a + size_b) / 2), then connect it with add_joint. Typical: a shelf, rail or foot "
        "positioned with a gap, or touching only along an edge."
    ),
    "external_dimensions": (
        "the overall extent misses a recorded requirement. Read the reported actual_mm vs min_mm/max_mm for the "
        "axis, then adjust the parts that define that extent (tallest legs, widest top) with resize_part and "
        "move_part, and re-check joints afterwards because resizing moves faces."
    ),
    "stock_fit": (
        "a part is bigger than standard stock. Split it into boards that need a glue-up, or reduce the size "
        "(not blocking)."
    ),
    "tool_access": (
        "a part or joint needs more than a hand saw, plane, chisel and drill: angled cuts, turned parts or "
        "bits larger than the limit. Use square cuts, box parts and smaller-diameter dowels (not blocking)."
    ),
}


def _joint_text(check: CheckResult) -> str:
    rules = list(
        dict.fromkeys(j["rule"] for j in check.details.get("joints", []) if "rule" in j)
    )
    lines = [f"- {r}: {_JOINT_RULES[r]}" for r in rules if r in _JOINT_RULES]
    return (
        "joint_validity - joints must be consistent with the geometry:\n"
        + "\n".join(lines)
    )


def guidance_for(checks: Iterable[CheckResult]) -> str:
    """Repair advice for the given (already filtered) checks; empty when there is nothing to say."""
    out: list[str] = []
    menu = False  # the joint menu is shown once, however many checks need it
    for c in checks:
        if c.check_id == "part_interference":
            out.append(_INTERFERENCE)
            menu = True
        elif c.check_id == "joint_validity":
            out.append(_joint_text(c))
            menu = True
        elif c.check_id == "fastening":
            out.append(f"fastening - {_OTHER['fastening']}")
            menu = True
        elif c.check_id in _OTHER:
            out.append(f"{c.check_id} - {_OTHER[c.check_id]}")
    return "\n\n".join([*dict.fromkeys(out), *([_JOINT_MENU] if menu else [])])
