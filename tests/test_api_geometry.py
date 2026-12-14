import asyncio
import json
import struct
import threading
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest

from src.api import geometry_routes
from src.domain.models import Part
from src.geometry.kernel import KernelUnavailable
from tests.api_helpers import make_app

pytestmark = pytest.mark.anyio


def part(part_id: str) -> Part:
    return Part(
        id=part_id,
        name="Panel",
        kind="box",
        size_mm=[600, 18, 400],
        position_mm=[0, 9, 0],
        material="oak",
        color="#c9a66b",
    )


class FakeModel:
    def __init__(self, parts: list[Part]) -> None:
        self.part_ids = [p.id for p in parts]


class FakeKernel:
    """Records `build` calls; optionally blocks until released or fails."""

    def __init__(self, error: Exception | None = None) -> None:
        self.builds = 0
        self.error = error
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()

    def build(self, parts: list[Part]) -> FakeModel:
        self.builds += 1
        self.entered.set()
        self.release.wait(5)
        if self.error:
            raise self.error
        return FakeModel(parts)


def stub_export(parts: list[Part], model: FakeModel) -> bytes:
    """A minimal GLB (header + JSON chunk) naming one node per part, like `src.geometry.glb`."""
    body = json.dumps({"nodes": [{"name": i} for i in model.part_ids]}).encode()
    body += b" " * (-len(body) % 4)
    return (
        struct.pack("<4sII", b"glTF", 2, 20 + len(body))
        + struct.pack("<I4s", len(body), b"JSON")
        + body
    )


def node_names(glb: bytes) -> list[str]:
    (length,) = struct.unpack_from("<I", glb, 12)
    return [n["name"] for n in json.loads(glb[20 : 20 + length])["nodes"]]


@pytest.fixture(autouse=True)
def stub_glb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(geometry_routes, "_export_glb", stub_export)


def setup(
    tmp_path: Path, kernel: Any = None
) -> tuple[httpx.AsyncClient, str, FakeKernel | None]:
    tmp_path.mkdir(exist_ok=True)
    app = make_app(tmp_path, kernel=kernel)
    store = app.state.store
    project_id = store.create_project("Table").id
    store.create_revision(project_id, None, "first", [part("P-001"), part("P-002")])
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )
    return client, project_id, kernel


@pytest.mark.requirement("GEOMETRY-007.S1")
async def test_revision_model_is_returned(tmp_path: Path) -> None:
    client, project_id, _ = setup(tmp_path, FakeKernel())
    async with client:
        response = await client.get(f"/api/projects/{project_id}/revisions/1/model.glb")
    assert response.status_code == 200
    assert response.headers["content-type"] == "model/gltf-binary"
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert node_names(response.content) == ["P-001", "P-002"]


@pytest.mark.requirement("GEOMETRY-007.S2")
async def test_unknown_project_or_revision_is_404(tmp_path: Path) -> None:
    client, project_id, _ = setup(tmp_path, FakeKernel())
    async with client:
        project = await client.get("/api/projects/nope/revisions/1/model.glb")
        revision = await client.get(
            f"/api/projects/{project_id}/revisions/99/model.glb"
        )
    for response in (project, revision):
        assert response.status_code == 404
        assert "detail" in response.json()


@pytest.mark.requirement("GEOMETRY-007.S3")
async def test_no_usable_kernel_is_503(tmp_path: Path) -> None:
    kernels = (None, FakeKernel(KernelUnavailable("no cad library")))
    for i, kernel in enumerate(kernels):
        client, project_id, _ = setup(tmp_path / str(i), kernel)
        async with client:
            response = await client.get(
                f"/api/projects/{project_id}/revisions/1/model.glb"
            )
            health = await client.get("/api/health")
        assert response.status_code == 503
        assert "detail" in response.json()
        assert health.status_code == 200


@pytest.mark.requirement("GEOMETRY-007.S4")
async def test_model_is_generated_once_per_revision(tmp_path: Path) -> None:
    kernel = FakeKernel()
    client, project_id, _ = setup(tmp_path, kernel)
    url = f"/api/projects/{project_id}/revisions/1/model.glb"
    async with client:
        first = await client.get(url)
        second = await client.get(url)
    assert first.content == second.content
    assert kernel.builds == 1


@pytest.mark.requirement("GEOMETRY-008.S1")
async def test_health_is_served_while_the_kernel_is_busy(tmp_path: Path) -> None:
    kernel = FakeKernel()
    kernel.release.clear()
    client, project_id, _ = setup(tmp_path, kernel)
    async with client:
        model = asyncio.create_task(
            client.get(f"/api/projects/{project_id}/revisions/1/model.glb")
        )
        assert await anyio.to_thread.run_sync(kernel.entered.wait, 5)
        health = await client.get("/api/health")
        assert health.status_code == 200
        assert not model.done()
        kernel.release.set()
        assert (await model).status_code == 200
