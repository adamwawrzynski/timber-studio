"""CadQueryKernel against the real CAD library (GEOMETRY-001.S2, 002-005, 008.S2)."""

import subprocess
import sys
import threading
import time

import pytest

from src.domain.models import Part
from src.geometry import GeometryError, KernelUnavailable, PartMeasurement  # noqa: F401  (eval)
from src.geometry.cadquery_kernel import CadQueryKernel

EPS = 1e-3


def box(pid, size, pos=(0, 0, 0), rot=(0, 0, 0)):
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=list(size),
        position_mm=list(pos),
        rotation_deg=list(rot),
        material="oak",
        color="#c8a165",
    )


def approx3(actual, expected):
    return all(abs(a - e) <= EPS for a, e in zip(actual, expected, strict=True))


@pytest.fixture(scope="module")
def kernel():
    k = CadQueryKernel()
    k.build([])  # warm-up: the first cadquery import is slow
    return k


@pytest.mark.requirement("GEOMETRY-001.S2")
def test_missing_cadquery_is_kernel_unavailable_on_build_not_construction(monkeypatch):
    monkeypatch.setitem(sys.modules, "cadquery", None)  # makes `import cadquery` fail
    k = CadQueryKernel()
    with pytest.raises(KernelUnavailable):
        k.build([box("P-1", (1, 1, 1))])


@pytest.mark.requirement("GEOMETRY-002.S1")
def test_unrotated_box_volume_and_bounds(kernel):
    m = kernel.build([box("P-1", (600, 18, 400), (0, 9, 0))]).measure("P-1")
    assert abs(m.volume_mm3 - 4_320_000) <= EPS
    assert approx3(m.bbox_min_mm, (-300, 0, -200))
    assert approx3(m.bbox_max_mm, (300, 18, 200))


@pytest.mark.requirement("GEOMETRY-002.S2")
def test_position_is_the_box_centre(kernel):
    m = kernel.build([box("P-1", (100, 50, 20), (10, 20, 30))]).measure("P-1")
    assert approx3(m.bbox_min_mm, (-40, -5, 20))
    assert approx3(m.bbox_max_mm, (60, 45, 40))


@pytest.mark.requirement("GEOMETRY-002.S3")
def test_rotation_follows_threejs_xyz_euler_order(kernel):
    m = kernel.build([box("P-1", (2, 4, 6), rot=(90, 0, 90))]).measure("P-1")
    extents = tuple(
        hi - lo for lo, hi in zip(m.bbox_min_mm, m.bbox_max_mm, strict=True)
    )
    assert approx3(extents, (4, 6, 2))


@pytest.mark.requirement("GEOMETRY-002.S4")
@pytest.mark.parametrize("bad", [{"size_mm": [0, 10, 10]}, {"kind": "sphere"}])
def test_unbuildable_part_raises_geometry_error_naming_it(kernel, bad):
    good = box("P-1", (1, 1, 1))
    broken = Part.model_construct(**{**box("P-2", (10, 10, 10)).model_dump(), **bad})
    with pytest.raises(GeometryError) as err:
        kernel.build([good, broken])
    assert err.value.part_id == "P-2"


@pytest.mark.requirement("GEOMETRY-002.S5")
def test_duplicate_ids_are_rejected(kernel):
    with pytest.raises(GeometryError) as err:
        kernel.build([box("P-1", (1, 1, 1)), box("P-1", (2, 2, 2))])
    assert err.value.part_id == "P-1"


@pytest.mark.requirement("GEOMETRY-002.S6")
def test_empty_list_builds_an_empty_model(kernel):
    assert kernel.build([]).part_ids == []


@pytest.mark.requirement("GEOMETRY-003.S1")
def test_measurement_of_a_rotated_part(kernel):
    m = kernel.build([box("P-1", (2, 4, 6), (10, 0, 0), (0, 90, 0))]).measure("P-1")
    assert abs(m.volume_mm3 - 48) <= EPS
    assert approx3(m.bbox_min_mm, (7, -2, -1))
    assert approx3(m.bbox_max_mm, (13, 2, 1))
    assert m.is_valid is True


_DETERMINISM_PARTS = [
    box("P-1", (600, 18, 400), (0, 9, 0)),
    box("P-2", (2, 4, 6), (10, 0, 0), (0, 90, 0)),
    box("P-3", (100, 50, 20), (10, 20, 30), (15, 30, 45)),
]

_CHILD = """
from src.domain.models import Part
from src.geometry.cadquery_kernel import CadQueryKernel
parts = [Part(id=i, name=i, kind="box", size_mm=s, position_mm=p, rotation_deg=r, material="oak", color="#c8a165")
         for i, s, p, r in [("P-1", [600, 18, 400], [0, 9, 0], [0, 0, 0]),
                            ("P-2", [2, 4, 6], [10, 0, 0], [0, 90, 0]),
                            ("P-3", [100, 50, 20], [10, 20, 30], [15, 30, 45])]]
m = CadQueryKernel().build(parts)
print(repr([m.measure(i) for i in m.part_ids]))
"""


@pytest.mark.requirement("GEOMETRY-003.S2")
def test_identical_input_gives_identical_measurements(kernel):
    def measured():
        m = kernel.build(_DETERMINISM_PARTS)
        return [m.measure(i) for i in m.part_ids]

    first = measured()
    assert first == measured()
    out = subprocess.run(
        [sys.executable, "-c", _CHILD],
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    assert eval(out.stdout.strip()) == first


@pytest.mark.requirement("GEOMETRY-003.S3")
def test_measure_unknown_part_id(kernel):
    with pytest.raises(GeometryError) as err:
        kernel.build([box("P-1", (1, 1, 1))]).measure("P-999")
    assert err.value.part_id == "P-999"


def kernel_pair(distance):
    return [box("A", (100, 100, 100)), box("B", (100, 100, 100), (distance, 0, 0))]


@pytest.mark.requirement("GEOMETRY-004.S1")
def test_overlapping_boxes(kernel):
    m = kernel.build(kernel_pair(50))
    assert abs(m.common_volume_mm3("A", "B") - 500_000) <= EPS
    assert m.distance_mm("A", "B") == 0


@pytest.mark.requirement("GEOMETRY-004.S2")
def test_touching_boxes_share_no_volume(kernel):
    m = kernel.build(kernel_pair(100))
    assert m.common_volume_mm3("A", "B") == 0
    assert m.distance_mm("A", "B") <= EPS


@pytest.mark.requirement("GEOMETRY-004.S3")
def test_separated_boxes(kernel):
    m = kernel.build(kernel_pair(105))
    assert m.common_volume_mm3("A", "B") == 0
    assert abs(m.distance_mm("A", "B") - 5) <= EPS


@pytest.mark.requirement("GEOMETRY-004.S4")
def test_overlap_is_symmetric_and_unknown_ids_rejected(kernel):
    m = kernel.build(kernel_pair(50))
    ab, ba = m.common_volume_mm3("A", "B"), m.common_volume_mm3("B", "A")
    assert abs(ab - ba) <= EPS and abs(ab - 500_000) <= EPS
    with pytest.raises(GeometryError) as err:
        m.common_volume_mm3("A", "ZZ")
    assert err.value.part_id == "ZZ"
    with pytest.raises(GeometryError) as err2:
        m.distance_mm("QQ", "A")
    assert err2.value.part_id == "QQ"


@pytest.mark.requirement("GEOMETRY-004.S5")
def test_contact_area(kernel):
    full = kernel.build(kernel_pair(100)).contact_area_mm2("A", "B", 0.5)
    assert abs(full - 10_000) <= EPS
    assert kernel.build(kernel_pair(105)).contact_area_mm2("A", "B", 0.5) == 0
    shifted = [box("A", (100, 100, 100)), box("B", (100, 100, 100), (100, 50, 50))]
    assert abs(kernel.build(shifted).contact_area_mm2("A", "B", 0.5) - 2_500) <= EPS
    edge = [box("A", (100, 100, 100)), box("B", (100, 100, 100), (100, 100, 0))]
    assert kernel.build(edge).contact_area_mm2("A", "B", 0.5) == 0


def _signed_volume(mesh):
    v = mesh.vertices_mm
    total = 0.0
    for i, j, k in mesh.triangles:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = v[i], v[j], v[k]
        total += (
            ax * (by * cz - bz * cy)
            - ay * (bx * cz - bz * cx)
            + az * (bx * cy - by * cx)
        ) / 6
    return total


@pytest.mark.requirement("GEOMETRY-005.S1")
def test_box_meshes_into_twelve_triangles_inside_its_bounding_box(kernel):
    m = kernel.build([box("P-1", (600, 18, 400), (0, 9, 0))])
    mesh = m.mesh("P-1")
    assert len(mesh.triangles) == 12
    n = len(mesh.vertices_mm)
    assert all(0 <= idx < n for tri in mesh.triangles for idx in tri)
    lo, hi = m.measure("P-1").bbox_min_mm, m.measure("P-1").bbox_max_mm
    assert all(
        lo[a] - 1e-6 <= p[a] <= hi[a] + 1e-6 for p in mesh.vertices_mm for a in range(3)
    )


@pytest.mark.requirement("GEOMETRY-005.S2")
def test_mesh_orientation_matches_the_solid(kernel):
    m = kernel.build([box("P-1", (100, 50, 20), (10, 20, 30), (15, 30, 45))])
    vol = m.measure("P-1").volume_mm3
    signed = _signed_volume(m.mesh("P-1"))
    assert signed > 0
    assert abs(signed - vol) / vol <= 1e-6


@pytest.mark.requirement("GEOMETRY-008.S2")
def test_concurrent_kernel_calls_never_overlap(kernel, monkeypatch):
    import cadquery as cq

    inside = 0
    peak = 0
    guard = threading.Lock()
    real_box, real_tess = cq.Solid.makeBox, cq.Shape.tessellate

    def instrument(real):
        def wrapped(*a, **kw):
            nonlocal inside, peak
            with guard:
                inside += 1
                peak = max(peak, inside)
            time.sleep(
                0.02
            )  # widen the window in which an unguarded call would overlap
            try:
                return real(*a, **kw)
            finally:
                with guard:
                    inside -= 1

        return wrapped

    earlier = kernel.build([box("E", (10, 10, 10))])
    monkeypatch.setattr(cq.Solid, "makeBox", staticmethod(instrument(real_box)))
    monkeypatch.setattr(cq.Shape, "tessellate", instrument(real_tess))

    results = {}

    def do_build():
        results["build"] = kernel.build([box(f"P-{i}", (10, 10, 10)) for i in range(4)])

    def do_mesh():
        results["mesh"] = earlier.mesh("E")

    threads = [threading.Thread(target=f) for f in (do_build, do_build, do_mesh)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    assert not any(t.is_alive() for t in threads)
    assert peak == 1
    assert len(results["mesh"].triangles) == 12
    assert results["build"].part_ids == ["P-0", "P-1", "P-2", "P-3"]


@pytest.mark.requirement("GEOMETRY-014.S1")
def test_sweep_over_a_free_path_is_clear(kernel):
    model = kernel.build(
        [box("P-1", (100, 100, 100)), box("P-2", (100, 100, 100), (500, 0, 0))]
    )
    assert model.sweep_blocker("P-1", ["P-2"], (0, 1, 0), [1, 100, 500], 1.0) is None


@pytest.mark.requirement("GEOMETRY-014.S2")
def test_sweep_reports_the_first_blocker_and_leaves_the_model_alone(kernel):
    plank = box(
        "P-2", (400, 20, 400), (0, 160, 0)
    )  # y 150..170: reached by the cube (y -50..50) at distance 100+
    model = kernel.build([box("P-1", (100, 100, 100)), plank])
    assert model.sweep_blocker("P-1", ["P-2"], (0, 1, 0), [1, 50, 120, 500], 1.0) == (
        "P-2",
        120,
    )
    assert approx3(model.measure("P-1").bbox_min_mm, (-50, -50, -50))
