"""CRUD for project requirements (REQUIREMENTS-002)."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from src.domain.requirements import (
    Priority,
    RequirementText,
    RequirementView,
    with_change_flags,
)
from src.store.requirements import RequirementNotFound
from src.store.sqlite import Store


class NewRequirement(BaseModel):
    text: RequirementText
    priority: Priority = "should"


class RequirementPatch(BaseModel):
    text: RequirementText | None = None
    priority: Priority | None = None


def make_requirements_router(store: Store) -> APIRouter:
    router = APIRouter()
    base = "/projects/{project_id}/requirements"

    def project_or_404(project_id: str) -> None:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")

    def view(project_id: str, req_id: str) -> RequirementView:
        revision = store.current_revision(project_id)
        return with_change_flags(
            [store.requirements.get(project_id, req_id)],
            revision.created_at if revision else None,
        )[0]

    def guarded(project_id: str, req_id: str, action):  # type: ignore[no-untyped-def]
        project_or_404(project_id)
        try:
            action()
        except RequirementNotFound:
            raise HTTPException(404, f"requirement {req_id} not found") from None

    @router.get(base)
    async def list_requirements(project_id: str) -> list[RequirementView]:
        project_or_404(project_id)
        revision = store.current_revision(project_id)
        return with_change_flags(
            store.requirements.list(project_id),
            revision.created_at if revision else None,
        )

    @router.post(base, status_code=201)
    async def create_requirement(
        project_id: str, body: NewRequirement
    ) -> RequirementView:
        project_or_404(project_id)
        created = store.requirements.create(
            project_id, body.text, body.priority, "user"
        )
        return view(project_id, created.id)

    @router.patch(base + "/{req_id}")
    async def patch_requirement(
        project_id: str, req_id: str, body: RequirementPatch
    ) -> RequirementView:
        guarded(
            project_id,
            req_id,
            lambda: store.requirements.update(
                project_id, req_id, text=body.text, priority=body.priority
            ),
        )
        return view(project_id, req_id)

    @router.post(base + "/{req_id}/confirm")
    async def confirm_requirement(project_id: str, req_id: str) -> RequirementView:
        guarded(
            project_id, req_id, lambda: store.requirements.confirm(project_id, req_id)
        )
        return view(project_id, req_id)

    @router.delete(base + "/{req_id}", status_code=204)
    async def delete_requirement(project_id: str, req_id: str) -> Response:
        guarded(
            project_id, req_id, lambda: store.requirements.delete(project_id, req_id)
        )
        return Response(status_code=204)

    return router
