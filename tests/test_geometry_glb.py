import json
import struct
import subprocess
import sys
import textwrap

import pytest

from src.domain.models import Part
from src.geometry.glb import export_glb
from src.geometry.kernel import Mesh, PartMeasurement

# Corner order and winding of a box, outward-facing (counter-clockwise seen from outside).
_FACES = (
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (3, 6, 2), (3, 7, 6), (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
)  # fmt: skip


def _box_mesh(part: Part) -> Mesh:
    (sx, sy, sz), (px, py, pz) = part.size_mm, part.position_mm
    xs, ys, zs = (
        (-sx / 2 + px, sx / 2 + px),
        (-sy / 2 + py, sy / 2 + py),
        (-sz / 2 + pz, sz / 2 + pz),
    )
    corners = tuple((x, y, z) for z in zs for y in ys for x in xs)
    # reorder to the face table's convention: 0..3 bottom ring, 4..7 top ring
    order = (0, 1, 3, 2, 4, 5, 7, 6)
    return Mesh(tuple(corners[i] for i in order), _FACES)


class FakeModel:
    def __init__(self, parts: list[Part]):
        self.part_ids = [p.id for p in parts]
        self._meshes = {p.id: _box_mesh(p) for p in parts}

    def mesh(self, part_id: str, tolerance_mm: float = 0.1) -> Mesh:
        return self._meshes[part_id]

    def measure(
        self, part_id: str
    ) -> PartMeasurement:  # pragma: no cover - unused by the writer
        raise AssertionError("the GLB writer must only tessellate")


def _part(pid, size, pos, color="#c8a47a"):
    return Part(
        id=pid,
        name=pid,
        kind="box",
        size_mm=size,
        position_mm=pos,
        material="oak",
        color=color,
    )


def _export(parts: list[Part]) -> bytes:
    return export_glb(parts, FakeModel(parts))


def _parse(data: bytes):
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    chunks, off = [], 12
    while off < len(data):
        clen, ctype = struct.unpack_from("<I4s", data, off)
        chunks.append((ctype, off + 8, clen))
        off += 8 + clen
    return magic, version, length, chunks


TWO = [
    _part("P-001", [600, 18, 400], [0, 9, 0]),
    _part("P-002", [40, 720, 40], [300, 360, 200]),
]


@pytest.mark.requirement("GEOMETRY-006.S1")
def test_container_structure_is_valid():
    data = _export(TWO)
    magic, version, length, chunks = _parse(data)
    assert (magic, version, length) == (b"glTF", 2, len(data))
    assert [c[0] for c in chunks] == [b"JSON", b"BIN\x00"]
    assert all(c[2] % 4 == 0 for c in chunks)
    (_, jstart, jlen), (_, bstart, blen) = chunks
    doc = json.loads(data[jstart : jstart + jlen])
    assert doc["asset"]["version"] == "2.0"
    assert len(doc["scenes"]) == 1
    assert doc["buffers"][0]["byteLength"] <= blen
    for view in doc["bufferViews"]:
        assert view["byteOffset"] + view["byteLength"] <= blen
    for acc in doc["accessors"]:
        view = doc["bufferViews"][acc["bufferView"]]
        assert acc["componentType"] == 5126 and acc["type"] == "VEC3"
        assert acc.get("byteOffset", 0) + acc["count"] * 12 <= view["byteLength"]
    assert bstart + blen == len(data)


@pytest.mark.requirement("GEOMETRY-006.S2")
def test_nodes_are_named_by_part_id_and_sized_in_metres():
    data = _export(TWO)
    _, _, _, chunks = _parse(data)
    doc = json.loads(data[chunks[0][1] : chunks[0][1] + chunks[0][2]])
    assert [n["name"] for n in doc["nodes"]] == ["P-001", "P-002"]
    assert doc["scenes"][0]["nodes"] == [0, 1]
    prim = doc["meshes"][doc["nodes"][0]["mesh"]]["primitives"][0]
    pos = doc["accessors"][prim["attributes"]["POSITION"]]
    assert pos["count"] == 36 and "indices" not in prim
    for got, want in zip(
        pos["min"] + pos["max"], [-0.3, 0.0, -0.2, 0.3, 0.018, 0.2], strict=True
    ):
        assert got == pytest.approx(want, abs=1e-6)
    normals = doc["accessors"][prim["attributes"]["NORMAL"]]
    assert normals["count"] == 36
    bstart = chunks[1][1]
    view = doc["bufferViews"][normals["bufferView"]]
    nx, ny, nz = struct.unpack_from(
        "<3f", data, bstart + view["byteOffset"] + normals.get("byteOffset", 0)
    )
    assert abs(nx * nx + ny * ny + nz * nz - 1) < 1e-6


@pytest.mark.requirement("GEOMETRY-006.S3")
def test_colour_is_converted_to_linear_rgb():
    parts = [
        _part("P-001", [1, 1, 1], [0, 0, 0], "#ff0000"),
        _part("P-002", [1, 1, 1], [0, 0, 0], "#808080"),
    ]
    data = _export(parts)
    _, _, _, chunks = _parse(data)
    doc = json.loads(data[chunks[0][1] : chunks[0][1] + chunks[0][2]])
    factors = [m["pbrMetallicRoughness"]["baseColorFactor"] for m in doc["materials"]]
    for got, want in zip(factors[0], [1, 0, 0, 1], strict=True):
        assert got == pytest.approx(want, abs=1e-4)
    for got, want in zip(factors[1], [0.21586] * 3 + [1], strict=True):
        assert got == pytest.approx(want, abs=1e-4)


@pytest.mark.requirement("GEOMETRY-006.S4")
def test_output_is_byte_for_byte_deterministic():
    first, second = _export(TWO), _export(TWO)
    script = textwrap.dedent(
        """
        import sys
        from tests.test_geometry_glb import TWO, _export
        sys.stdout.buffer.write(_export(TWO))
        """
    )
    other = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, check=True
    ).stdout
    assert first == second == other


@pytest.mark.requirement("GEOMETRY-006.S5")
def test_empty_design_exports_an_empty_scene():
    data = _export([])
    magic, version, length, chunks = _parse(data)
    assert (magic, version, length) == (b"glTF", 2, len(data))
    doc = json.loads(data[chunks[0][1] : chunks[0][1] + chunks[0][2]])
    assert doc["scenes"] == [{"nodes": []}] and doc.get("nodes", []) == []
