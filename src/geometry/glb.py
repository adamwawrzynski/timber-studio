"""Deterministic GLB (glTF 2.0 binary) writer: one flat-shaded node per part, metres, y up. Stdlib only."""

import json
import math
import struct

from src.domain.models import Part
from src.geometry.kernel import BuiltModel

_FLOAT, _ARRAY_BUFFER = 5126, 34962
_FASTENER = {
    "dowel": "#d9c29a",
    "screw": "#8a8d91",
    "tenon": "#b5824f",
    "dovetail": "#a06a3a",
}


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _normal(a: tuple, b: tuple, c: tuple) -> tuple[float, float, float]:
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    n = (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )
    length = math.sqrt(sum(x * x for x in n))
    return (n[0] / length, n[1] / length, n[2] / length) if length else (0.0, 1.0, 0.0)


def _chunk(kind: bytes, payload: bytes, pad: bytes) -> bytes:
    payload += pad * (-len(payload) % 4)
    return struct.pack("<I4s", len(payload), kind) + payload


def export_glb(parts: list[Part], model: BuiltModel) -> bytes:
    nodes, meshes, materials, views, accessors = [], [], [], [], []
    binary = bytearray()
    # fasteners ride along as their own nodes ("joint:<id>") so dowels, screws and tenons show in the model
    items = [(p.id, model.mesh(p.id), p.color) for p in parts]
    seen: set[str] = set()
    for part in parts:
        for joint in part.joints:
            if joint.id in model.joint_ids and joint.id not in seen:
                seen.add(joint.id)
                items.append(
                    (
                        f"joint:{joint.id}",
                        model.joint_mesh(joint.id),
                        _FASTENER[joint.kind],
                    )
                )
    for i, (node_name, mesh, color) in enumerate(items):
        positions, normals = [], []
        for tri in mesh.triangles:
            corners = [mesh.vertices_mm[k] for k in tri]
            n = _normal(*corners)
            positions += [tuple(x / 1000 for x in c) for c in corners]
            normals += [n] * 3
        attributes = {}
        for name, data in (("POSITION", positions), ("NORMAL", normals)):
            views.append(
                {
                    "buffer": 0,
                    "byteOffset": len(binary),
                    "byteLength": 12 * len(data),
                    "target": _ARRAY_BUFFER,
                }
            )
            accessor = {
                "bufferView": len(views) - 1,
                "componentType": _FLOAT,
                "count": len(data),
                "type": "VEC3",
            }
            floats = [x for v in data for x in v]
            binary += struct.pack(f"<{len(floats)}f", *floats)
            if name == "POSITION" and data:
                packed = struct.unpack(f"<{len(floats)}f", binary[-4 * len(floats) :])
                accessor["min"] = [min(packed[k::3]) for k in range(3)]
                accessor["max"] = [max(packed[k::3]) for k in range(3)]
            attributes[name] = len(accessors)
            accessors.append(accessor)
        meshes.append({"primitives": [{"attributes": attributes, "material": i}]})
        rgb = [_linear(int(color[k : k + 2], 16)) for k in (1, 3, 5)]
        materials.append(
            {
                "pbrMetallicRoughness": {
                    "baseColorFactor": [*rgb, 1],
                    "metallicFactor": 0,
                    "roughnessFactor": 0.85,
                }
            }
        )
        nodes.append({"name": node_name, "mesh": i})
    doc: dict = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
    }
    if nodes:
        doc |= {
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(binary)}],
        }
    body = _chunk(
        b"JSON", json.dumps(doc, sort_keys=True, separators=(",", ":")).encode(), b" "
    )
    if binary:
        body += _chunk(b"BIN\x00", bytes(binary), b"\x00")
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body
