"""Part kinds, taper and joints (BACKEND-API-001.S5)."""

import pytest
from pydantic import ValidationError

from src.domain.models import Joint, Part

BASE = {
    "id": "P-001",
    "name": "Leg",
    "kind": "box",
    "size_mm": [40, 750, 40],
    "position_mm": [0, 375, 0],
    "material": "oak",
    "color": "#c9a66b",
}
JOINT = {
    "id": "J-001",
    "kind": "tenon",
    "role": "tenon",
    "with_part": "P-002",
    "position_mm": [0, 0, 0],
    "axis": "y",
    "width_mm": 20,
    "length_mm": 40,
}


@pytest.mark.requirement("BACKEND-API-001.S5")
def test_kinds_taper_and_joints_validate() -> None:
    Part(**{**BASE, "kind": "cylinder", "size_mm": [40, 300, 40]})
    tapered = Part(**{**BASE, "kind": "tapered_leg", "taper_ratio": 0.6})
    assert tapered.taper_ratio == 0.6
    boxed = Part(**{**BASE, "joints": [JOINT]})
    assert boxed.joints[0] == Joint(**JOINT) and boxed.joints[0].thickness_mm is None
    assert Part(**BASE).joints == [] and Part(**BASE).taper_ratio == 1
    for bad in (
        {"kind": "cylinder", "size_mm": [40, 300, 30]},
        {"taper_ratio": 0.6},
        {"kind": "tapered_leg", "taper_ratio": 0.05},
        {"joints": [{**JOINT, "width_mm": 0}]},
    ):
        with pytest.raises(ValidationError):
            Part(**{**BASE, **bad})
