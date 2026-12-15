from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, StringConstraints

from src.api.manager import RunManager
from src.settings.runtime import config_payload, run_blocker
from src.domain.models import Message, Project, Revision, RevisionSummary
from src.store.sqlite import ProjectSummary, RunRow, Store

router = APIRouter()

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class NewProject(BaseModel):
    name: NonBlank


def _store(request: Request) -> Store:
    return request.app.state.store


def _project_or_404(request: Request, project_id: str) -> Project:
    project = _store(request).get_project(project_id)
    if project is None:
        raise HTTPException(404, f"project {project_id} not found")
    return project


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/config")
async def config(request: Request) -> dict[str, Any]:
    return config_payload(request.app.state.settings)


@router.get("/projects")
async def list_projects(request: Request) -> list[ProjectSummary]:
    return _store(request).list_projects()


@router.post("/projects", status_code=201)
async def create_project(body: NewProject, request: Request) -> Project:
    return _store(request).create_project(body.name)


@router.get("/projects/{project_id}")
async def get_project(project_id: str, request: Request) -> dict[str, Any]:
    project = _project_or_404(request, project_id)
    return {
        "project": project,
        "current_revision": _store(request).current_revision(project_id),
    }


@router.get("/projects/{project_id}/messages")
async def list_messages(project_id: str, request: Request) -> list[Message]:
    _project_or_404(request, project_id)
    return _store(request).list_messages(project_id)


@router.get("/projects/{project_id}/revisions")
async def list_revisions(project_id: str, request: Request) -> list[RevisionSummary]:
    _project_or_404(request, project_id)
    return _store(request).list_revisions(project_id)


@router.get("/projects/{project_id}/revisions/{number}")
async def get_revision(project_id: str, number: int, request: Request) -> Revision:
    _project_or_404(request, project_id)
    revision = _store(request).get_revision(project_id, number)
    if revision is None:
        raise HTTPException(404, f"revision {number} not found")
    return revision


@router.get("/projects/{project_id}/runs")
async def list_runs(project_id: str, request: Request) -> list[dict[str, Any]]:
    _project_or_404(request, project_id)
    runs: list[RunRow] = _store(request).list_runs(project_id)
    return [
        {"run_id": r.run_id, "status": r.status, "created_at": r.created_at}
        for r in runs
    ]


class NewRun(BaseModel):
    message: NonBlank


def _manager(request: Request) -> RunManager:
    return request.app.state.manager


def _run_or_404(request: Request, run_id: str) -> RunRow:
    run = _store(request).get_run(run_id)
    if run is None:
        raise HTTPException(404, f"run {run_id} not found")
    return run


@router.post("/projects/{project_id}/runs", status_code=202)
async def start_run(project_id: str, body: NewRun, request: Request) -> dict[str, str]:
    _project_or_404(request, project_id)
    blocked = run_blocker(request.app.state.settings)
    if blocked:
        raise HTTPException(*blocked)
    if _store(request).active_run_id(project_id):
        raise HTTPException(409, "a run is already active for this project")
    return {"run_id": _manager(request).start_run(project_id, body.message)}


@router.get("/runs/{run_id}")
async def get_run(run_id: str, request: Request) -> dict[str, Any]:
    run = _run_or_404(request, run_id)
    return {
        "run_id": run.run_id,
        "project_id": run.project_id,
        "status": run.status,
        "events": _store(request).list_events(run_id),
    }


@router.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: str, request: Request) -> Response:
    _run_or_404(request, run_id)
    return Response(
        status_code=202 if _manager(request).request_cancel(run_id) else 200
    )


def _frame(event: Any) -> str:
    return f"id: {event.seq}\nevent: agent_event\ndata: {event.model_dump_json()}\n\n"


@router.get("/runs/{run_id}/events")
async def stream_events(
    run_id: str,
    request: Request,
    after: Annotated[int | None, Query(ge=0)] = None,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    _run_or_404(request, run_id)
    store, manager = _store(request), _manager(request)
    if after is None:
        after = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0

    async def stream() -> AsyncIterator[str]:
        queue = manager.subscribe(
            run_id
        )  # register before replaying: nothing can slip between the two
        try:
            last = after
            for event in store.list_events(run_id, after):
                yield _frame(event)
                last = event.seq
            if store.get_run(run_id).status != "running":  # type: ignore[union-attr]
                return
            while True:
                event = await queue.get()
                if event.seq <= last:
                    continue
                yield _frame(event)
                last = event.seq
                if event.type == "run.finished":
                    return
        finally:
            manager.unsubscribe(run_id, queue)

    return StreamingResponse(stream(), media_type="text/event-stream")
