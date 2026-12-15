"""Restore and diff of revisions (BACKEND-API-040, 041). Restore appends; nothing is ever deleted."""

from typing import Any

from fastapi import APIRouter, HTTPException

from src.domain.models import Part, Revision
from src.store.sqlite import Store


def make_revisions_router(store: Store) -> APIRouter:
    router = APIRouter()

    def revision_or_404(project_id: str, number: int) -> Revision:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        revision = store.get_revision(project_id, number)
        if revision is None:
            raise HTTPException(404, f"revision {number} not found")
        return revision

    @router.post("/projects/{project_id}/revisions/{number}/restore", status_code=201)
    async def restore(project_id: str, number: int) -> Revision:
        source = revision_or_404(project_id, number)
        if store.active_run_id(project_id):
            raise HTTPException(409, "a run is already active for this project")
        return store.create_revision(
            project_id, None, f"Restored from Rev.{number:02d}", source.parts
        )

    @router.get("/projects/{project_id}/revisions/{a}/diff/{b}")
    async def diff(project_id: str, a: int, b: int) -> dict[str, Any]:
        before = {p.id: p for p in revision_or_404(project_id, a).parts}
        after = {p.id: p for p in revision_or_404(project_id, b).parts}
        return {
            "from": a,
            "to": b,
            "added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys()),
            "modified": [
                {"part_id": pid, "fields": _changed(before[pid], after[pid])}
                for pid in sorted(before.keys() & after.keys())
                if before[pid] != after[pid]
            ],
            "requirements_preserved": None,  # filled once requirements exist (Phase 5.2)
        }

    return router


def _changed(a: Part, b: Part) -> list[str]:
    da, db = a.model_dump(), b.model_dump()
    return sorted(k for k in da if da[k] != db[k])
