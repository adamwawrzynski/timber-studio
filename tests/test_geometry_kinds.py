"""Cylinders, tapered legs, joint geometry and GLB export of them (GEOMETRY-010..012)."""

import json
import math
import struct

import pytest

from src.domain.models import Joint, Part
from src.geometry.cadquery_kernel import CadQueryKernel
from src.geometry.glb import export_glb


def part(pid, kind="box", size=(100, 100, 100), pos=(0, 0, 0), **kw):
    return Part(
        id=pid,
        name=pid,
        kind=kind,
        size_mm=list(size),
        position_mm=list(pos),
        material="oak",
        color="#c8a165",
        **kw,
    )


def joint(role, kind="tenon", with_part="P-2", **kw):
    base = {
        "id": "J-001",
        "kind": kind,
        "role": role,
        "with_part": with_part,
        "position_mm": [0, 20, 0],
        "axis": "y",
        "width_mm": 20,
        "length_mm": 40,
    }
    return Joint(**(base | kw))


@pytest.fixture(scope="module")
def kernel():
    k = CadQueryKernel()
    k.build([])
    return k


def signed_volume(mesh) -> float:
    total = 0.0
    for i, j, k in mesh.triangles:
        a, b, c = (mesh.vertices_mm[n] for n in (i, j, k))
        total += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        ) / 6
    return total


@pytest.mark.requirement("GEOMETRY-010.S1")
def test_cylinder_volume_bounds_and_tessellation(kernel):
    model = kernel.build([part("P-1", "cylinder", (40, 300, 40), (0, 150, 0))])
    m = model.measure("P-1")
    expected = math.pi * 20**2 * 300
    assert abs(m.volume_mm3 - expected) / expected < 0.005
    assert all(abs(a - e) < 0.01 for a, e in zip(m.bbox_min_mm, (-20, 0, -20)))
    assert all(abs(a - e) < 0.01 for a, e in zip(m.bbox_max_mm, (20, 300, 20)))
    assert abs(signed_volume(model.mesh("P-1")) - m.volume_mm3) / m.volume_mm3 < 0.01


@pytest.mark.requirement("GEOMETRY-010.S2")
def test_tapered_leg_is_a_valid_frustum(kernel):
    leg = part("P-1", "tapered_leg", (60, 600, 60), (0, 300, 0), taper_ratio=0.5)
    m = kernel.build([leg]).measure("P-1")
    expected = 600 / 3 * (3600 + 900 + 1800)
    assert abs(m.volume_mm3 - expected) / expected < 0.005
    assert all(abs(a - e) < 0.01 for a, e in zip(m.bbox_min_mm, (-30, 0, -30)))
    assert all(abs(a - e) < 0.01 for a, e in zip(m.bbox_max_mm, (30, 600, 30)))
    assert m.is_valid


@pytest.mark.requirement("GEOMETRY-010.S3")
def test_contact_with_a_curved_part_uses_planar_faces_only(kernel):
    plank = part("P-1", size=(400, 20, 400), pos=(0, 10, 0))
    post = part("P-2", "cylinder", (40, 300, 40), (0, 170, 0))
    area = kernel.build([plank, post]).contact_area_mm2("P-1", "P-2", 0.5)
    assert abs(area - math.pi * 400) / (math.pi * 400) < 0.01


def _gltf(data: bytes) -> dict:
    return json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])


def pair(post_joint, rail_joint):
    rail = part("P-2", size=(300, 20, 300), pos=(0, 10, 0), joints=[rail_joint])
    post = part("P-1", size=(100, 100, 100), pos=(0, 70, 0), joints=[post_joint])
    return post, rail


@pytest.mark.requirement("GEOMETRY-011.S1")
def test_tenon_adds_to_one_part_and_cuts_the_other(kernel):
    plain = kernel.build(
        [part("P-1", pos=(0, 70, 0)), part("P-2", size=(300, 20, 300), pos=(0, 10, 0))]
    )
    post, rail = pair(
        joint("tenon", with_part="P-2"), joint("mortise", with_part="P-1")
    )
    model = kernel.build([post, rail])
    assert (
        abs(model.measure("P-1").volume_mm3 - plain.measure("P-1").volume_mm3 - 8000)
        < 1
    )
    assert (
        abs(plain.measure("P-2").volume_mm3 - model.measure("P-2").volume_mm3 - 8000)
        < 1
    )
    assert model.measure("P-1").is_valid and model.measure("P-2").is_valid
    assert model.common_volume_mm3("P-1", "P-2") < 1


@pytest.mark.requirement("GEOMETRY-011.S2")
def test_dowel_bores_both_parts(kernel):
    plain = kernel.build(
        [part("P-1", pos=(0, 70, 0)), part("P-2", size=(300, 20, 300), pos=(0, 10, 0))]
    )
    kw = {"kind": "dowel", "width_mm": 10, "length_mm": 30}
    post, rail = pair(
        joint("hole", with_part="P-2", **kw), joint("hole", with_part="P-1", **kw)
    )
    model = kernel.build([post, rail])
    bore = math.pi * 25 * 15
    for pid in ("P-1", "P-2"):
        lost = plain.measure(pid).volume_mm3 - model.measure(pid).volume_mm3
        assert abs(lost - bore) / bore < 0.01


@pytest.mark.requirement("GEOMETRY-011.S3")
def test_joint_to_a_missing_part_is_ignored(kernel):
    lone = part("P-1", pos=(0, 70, 0), joints=[joint("tenon", with_part="P-9")])
    model = kernel.build([lone])
    assert abs(model.measure("P-1").volume_mm3 - 1_000_000) < 1


@pytest.mark.requirement("GEOMETRY-012.S1")
def test_mixed_model_exports_deterministically(kernel):
    post, rail = pair(
        joint("tenon", with_part="P-2"), joint("mortise", with_part="P-1")
    )
    parts = [
        post,
        rail,
        part("P-3", "cylinder", (40, 300, 40), (500, 150, 0)),
        part("P-4", "tapered_leg", (60, 600, 60), (-500, 300, 0), taper_ratio=0.5),
    ]
    first = export_glb(parts, kernel.build(parts))
    assert first == export_glb(parts, kernel.build(parts))
    length = struct.unpack_from("<I", first, 12)[0]
    gltf = json.loads(first[20 : 20 + length])
    # the tenon is a fastener node of its own, after the parts
    assert [n["name"] for n in gltf["nodes"]] == [
        "P-1",
        "P-2",
        "P-3",
        "P-4",
        "joint:J-001",
    ]


@pytest.mark.requirement("GEOMETRY-013.S1")
def test_every_joint_is_a_solid_in_the_model(kernel):
    kw = {"kind": "dowel", "width_mm": 10, "length_mm": 30}
    post, rail = pair(
        joint("hole", with_part="P-2", **kw), joint("hole", with_part="P-1", **kw)
    )
    model = kernel.build([post, rail])
    assert model.joint_ids == ["J-001"]
    dowel = model.joint_mesh("J-001")
    assert abs(abs(signed_volume(dowel)) - math.pi * 25 * 30) / (math.pi * 750) < 0.01
    gltf = _gltf(export_glb([post, rail], model))
    assert [n["name"] for n in gltf["nodes"]] == ["P-1", "P-2", "joint:J-001"]
    lone = part("P-1", joints=[joint("tenon", with_part="P-9")])
    assert (
        kernel.build([lone]).joint_ids == []
    )  # a joint without its partner is not in the model


@pytest.mark.requirement("GEOMETRY-013.S2")
def test_dovetail_widens_towards_its_socket(kernel):
    plain = kernel.build(
        [part("P-1", pos=(0, 70, 0)), part("P-2", size=(300, 20, 300), pos=(0, 10, 0))]
    )
    post, rail = pair(
        joint("tenon", "dovetail", with_part="P-2"),
        joint("mortise", "dovetail", with_part="P-1"),
    )
    model = kernel.build([post, rail])
    socket = (
        (20 + 17) / 2 * 20 * 20
    )  # width 20 at y=0 falling to 14 at y=40, so 17 at the rail's top
    assert (
        abs(plain.measure("P-2").volume_mm3 - model.measure("P-2").volume_mm3 - socket)
        < 1
    )
    wide = [v for v in model.joint_mesh("J-001").vertices_mm if v[1] < 20 - 1e-6]
    assert max(abs(v[0]) for v in wide) == pytest.approx(10)  # wide end inside the rail
    assert model.measure("P-1").is_valid and model.measure("P-2").is_valid
