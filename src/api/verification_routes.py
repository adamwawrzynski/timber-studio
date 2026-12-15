"""GET /projects/{id}/verification: the latest stored report, marked stale if the design moved on (VERIFY-008)."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from src.store.sqlite import Store
from src.verify.requirement_staleness import apply_requirement_staleness
from src.verify.models import VerificationReport, mark_stale


def latest_report(store: Store, project_id: str) -> VerificationReport | None:
    """Newest finished `verify_design` step (ok, valid output) over runs newest first; runs no check."""
    for run in reversed(store.list_runs(project_id)):
        events = store.list_events(run.run_id)
        names = {
            e.payload.step_id: e.payload.name
            for e in events
            if e.type == "step.started"
        }
        for e in reversed(events):
            p = e.payload
            if (
                e.type != "step.finished"
                or p.status != "ok"
                or names.get(p.step_id) != "verify_design"
            ):
                continue
            try:
                return VerificationReport.model_validate(p.output)
            except ValidationError:
                continue
    return None


def make_verification_router(store: Store) -> APIRouter:
    router = APIRouter()

    @router.get("/projects/{project_id}/verification")
    async def get_verification(project_id: str) -> dict[str, Any]:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        current = store.current_revision(project_id)
        report = latest_report(store, project_id)
        if report is not None and current is not None:
            report = apply_requirement_staleness(
                store, project_id, mark_stale(report, current.id)
            )
        return {
            "revision_number": current.number if current else None,
            "report": report.model_dump(mode="json") if report else None,
            "stale": report.stale if report else False,
        }

    return router
