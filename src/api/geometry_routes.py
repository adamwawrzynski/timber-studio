"""GET /projects/{id}/revisions/{n}/model.glb: a revision's parts as an immutable GLB (GEOMETRY-007, 008)."""

import asyncio
from collections import OrderedDict

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from src.domain.models import Part
from src.geometry.kernel import BuiltModel, GeometryKernel, KernelUnavailable
from src.store.sqlite import Store

CACHE_SIZE = 32
IMMUTABLE = "public, max-age=31536000, immutable"


def _export_glb(parts: list[Part], model: BuiltModel) -> bytes:
    # imported late: the GLB writer lands separately
    from src.geometry.glb import export_glb

    return export_glb(parts, model)


def make_geometry_router(store: Store, kernel: GeometryKernel | None) -> APIRouter:
    router = APIRouter()
    cache: OrderedDict[str, bytes] = OrderedDict()
    lock = asyncio.Lock()  # one build at a time: the kernel is serialised anyway

    def build_glb(parts: list[Part]) -> bytes:
        assert kernel is not None
        return _export_glb(parts, kernel.build(parts))

    @router.get("/projects/{project_id}/revisions/{number}/model.glb")
    async def model_glb(project_id: str, number: int) -> Response:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        revision = store.get_revision(project_id, number)
        if revision is None:
            raise HTTPException(404, f"revision {number} not found")
        if kernel is None:
            raise HTTPException(503, "no geometry kernel is configured")
        async with lock:
            glb = cache.get(revision.id)
            if glb is None:
                try:
                    glb = await asyncio.to_thread(build_glb, revision.parts)
                except KernelUnavailable as exc:
                    raise HTTPException(503, f"geometry kernel unavailable: {exc}")
                cache[revision.id] = glb
                if len(cache) > CACHE_SIZE:
                    cache.popitem(last=False)
        return Response(
            glb, media_type="model/gltf-binary", headers={"Cache-Control": IMMUTABLE}
        )

    return router
