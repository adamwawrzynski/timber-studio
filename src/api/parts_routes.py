"""POST /projects/{id}/parts/{part_id}/lock: locking is a project change, so it is a revision (BACKEND-API-043)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.domain.models import Revision
from src.store.sqlite import Store


class LockBody(BaseModel):
    locked: bool


def make_parts_router(store: Store) -> APIRouter:
    router = APIRouter()

    @router.post("/projects/{project_id}/parts/{part_id}/lock")
    async def lock_part(project_id: str, part_id: str, body: LockBody) -> Revision:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        current = store.current_revision(project_id)
        part = (
            next((p for p in current.parts if p.id == part_id), None)
            if current
            else None
        )
        if current is None or part is None:
            raise HTTPException(404, f"part {part_id} not found")
        if store.active_run_id(project_id):
            raise HTTPException(409, "a run is already active for this project")
        if part.locked == body.locked:
            return current
        parts = [
            p.model_copy(update={"locked": body.locked}) if p.id == part_id else p
            for p in current.parts
        ]
        verb = "Lock" if body.locked else "Unlock"
        return store.create_revision(project_id, None, f"{verb} {part_id}", parts)

    return router
