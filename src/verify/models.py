"""Typed, revision-bound verification reports and the pure verdict rule (VERIFY-001, 002, 008)."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class CheckStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    NOT_EVALUATED = "NOT_EVALUATED"
    INCONCLUSIVE = "INCONCLUSIVE"
    STALE = "STALE"


class Verdict(StrEnum):
    PASS = "PASS"
    REPAIR = "REPAIR"
    INCONCLUSIVE = "INCONCLUSIVE"


class CheckResult(BaseModel):
    check_id: str
    status: CheckStatus
    required: bool
    message: str
    part_ids: list[str] = Field(default_factory=list)
    requirement_ids: list[str] = Field(
        default_factory=list
    )  # REQ-xxx this check depends on
    details: dict[str, Any] = Field(default_factory=dict)


class VerificationReport(BaseModel):
    revision_id: str
    revision_number: int
    verdict: Verdict
    stale: bool = False
    summary: str
    checks: list[CheckResult]


class DimensionTarget(BaseModel):
    """A bound on the design's overall extent along one axis (VERIFY-016)."""

    axis: Literal["x", "y", "z"]
    min_mm: float | None = None
    max_mm: float | None = None

    @model_validator(mode="after")
    def _has_a_bound(self) -> "DimensionTarget":
        if self.min_mm is None and self.max_mm is None:
            raise ValueError("a dimension target needs min_mm or max_mm")
        return self


class VerifyConfig(BaseModel):
    interference_tolerance_mm3: float = 1.0
    contact_tolerance_mm: float = 0.5
    min_contact_area_mm2: float = (
        100.0  # edge or corner touching must not count as a joint
    )
    stock_max_length_mm: float = 2440.0  # sheet / long board
    stock_max_width_mm: float = 1220.0
    stock_max_thickness_mm: float = 100.0
    max_drill_mm: float = 25.0  # largest bit a hand drill is assumed to have
    dimension_targets: list[DimensionTarget] = Field(default_factory=list)


_UNSETTLED = {CheckStatus.INCONCLUSIVE, CheckStatus.NOT_EVALUATED, CheckStatus.STALE}


def decide(checks: list[CheckResult]) -> Verdict:
    required = [c for c in checks if c.required]
    if any(c.status is CheckStatus.FAIL for c in required):
        return Verdict.REPAIR
    if not required or any(c.status in _UNSETTLED for c in required):
        return Verdict.INCONCLUSIVE
    return Verdict.PASS


def summarize(verdict: Verdict, checks: list[CheckResult]) -> str:
    """One line: the first blocking required check (+ how many more), or the pass tally."""
    required = [c for c in checks if c.required]
    if verdict is Verdict.PASS:
        skipped = sum(1 for c in checks if c.status is CheckStatus.NOT_EVALUATED)
        tail = f", {skipped} not evaluated" if skipped else ""
        return f"PASS - {len(required)} of {len(required)} required checks passed{tail}"
    if not required:
        return "INCONCLUSIVE - no required check was evaluated"
    blocking = [c for c in required if c.status is CheckStatus.FAIL] or [
        c for c in required if c.status in _UNSETTLED
    ]
    rest = (
        sum(
            1
            for c in required
            if c.status is CheckStatus.FAIL or c.status in _UNSETTLED
        )
        - 1
    )
    more = f" (+{rest} more issue{'s' if rest > 1 else ''})" if rest else ""
    return f"{verdict.value} - {blocking[0].check_id}: {blocking[0].message}{more}"


def mark_stale(
    report: VerificationReport, current_revision_id: str
) -> VerificationReport:
    """Return `report` unchanged for its own revision, else a stale copy; never mutates."""
    if report.revision_id == current_revision_id:
        return report
    return report.model_copy(
        update={
            "stale": True,
            "verdict": Verdict.INCONCLUSIVE,
            "summary": f"INCONCLUSIVE - stale: the design changed after revision {report.revision_number}",
            "checks": [
                c.model_copy(update={"status": CheckStatus.STALE})
                for c in report.checks
            ],
        }
    )
