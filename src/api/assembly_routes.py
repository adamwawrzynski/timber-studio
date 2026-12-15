"""GET /projects/{id}/revisions/{n}/assembly: the assembly plan of a revision (ASSEMBLY-005)."""

import asyncio
from collections import OrderedDict

from fastapi import APIRouter, HTTPException

from src.assembly.plan import Step, plan_assembly
from src.domain.models import Part
from src.geometry.kernel import GeometryError, GeometryKernel, KernelUnavailable
from src.store.sqlite import Store

CACHE_SIZE = 32


def make_assembly_router(store: Store, kernel: GeometryKernel | None) -> APIRouter:
    router = APIRouter()
    cache: OrderedDict[str, list[Step]] = OrderedDict()

    def plan(parts: list[Part]) -> list[Step]:
        model = None
        if kernel is not None:
            try:
                model = kernel.build(parts)
            except (KernelUnavailable, GeometryError):
                pass  # the plan is still returned, every motion check inconclusive
        return plan_assembly(parts, model)

    @router.get("/projects/{project_id}/revisions/{number}/assembly")
    async def assembly(project_id: str, number: int) -> dict:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        revision = store.get_revision(project_id, number)
        if revision is None:
            raise HTTPException(404, f"revision {number} not found")
        steps = cache.get(revision.id)
        if steps is None:
            steps = await asyncio.to_thread(plan, revision.parts)
            cache[revision.id] = steps
            if len(cache) > CACHE_SIZE:
                cache.popitem(last=False)
        return {"revision_number": number, "steps": [s.model_dump() for s in steps]}

    return router
