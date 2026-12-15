"""Read-time link between requirement edits and checks (REQUIREMENTS-004). Stored events are never changed."""

from datetime import datetime

from src.store.sqlite import Store
from src.verify.models import (
    CheckStatus,
    VerificationReport,
    decide,
    summarize,
)


def _ran_at(store: Store, project_id: str, revision_id: str) -> datetime | None:
    """When the newest finished `verify_design` step for this revision ended."""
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
                e.type == "step.finished"
                and p.status == "ok"
                and names.get(p.step_id) == "verify_design"
                and p.output.get("revision_id") == revision_id
            ):
                return e.ts
    return None


def apply_requirement_staleness(
    store: Store, project_id: str, report: VerificationReport
) -> VerificationReport:
    depends = {rid for c in report.checks for rid in c.requirement_ids}
    if report.stale or not depends:
        return report
    ran_at = _ran_at(store, project_id, report.revision_id)
    if ran_at is None:
        return report
    edited = store.requirements.edited_after(project_id, ran_at) & depends
    if not edited:
        return report
    checks = []
    for c in report.checks:
        hit = sorted(edited & set(c.requirement_ids))
        if hit:
            c = c.model_copy(
                update={
                    "status": CheckStatus.STALE,
                    "message": f"stale: {', '.join(hit)} changed after this check ran",
                }
            )
        checks.append(c)
    verdict = decide(checks)
    return report.model_copy(
        update={
            "checks": checks,
            "verdict": verdict,
            "summary": summarize(verdict, checks),
        }
    )
