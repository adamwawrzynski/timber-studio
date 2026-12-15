"""The harness-side completion gate: verifies the current revision and tells the agent what to fix."""

import asyncio
from collections.abc import Callable
from typing import Any

from src.agent.ports import GateOutcome, ProjectState
from src.geometry.kernel import GeometryKernel
from src.verify.guidance import guidance_for
from src.verify.models import CheckStatus, VerificationReport, VerifyConfig

Verify = Callable[[Any, GeometryKernel, VerifyConfig], VerificationReport]


def default_verify() -> Verify:
    # Imported lazily so this module loads before/without the engine (and its kernel) being present.
    from src.verify.engine import verify_revision

    return verify_revision


def feedback_for(report: VerificationReport) -> str:
    """One deterministic line per failing or inconclusive required check, then static repair guidance for them."""
    blocking = (CheckStatus.FAIL, CheckStatus.INCONCLUSIVE)
    failing = [c for c in report.checks if c.required and c.status in blocking]
    lines = "\n".join(f"{c.check_id}: {c.status.value} - {c.message}" for c in failing)
    guidance = guidance_for(failing)
    return f"{lines}\n\nHow to fix:\n{guidance}" if guidance else lines


class VerificationGate:
    def __init__(
        self,
        kernel: GeometryKernel,
        config: VerifyConfig,
        max_repair_rounds: int = 2,
        verify: Verify | None = None,
    ) -> None:
        self._kernel = kernel
        self._config = config
        self.max_repair_rounds = max_repair_rounds
        self._verify = verify

    async def check(self, project: ProjectState) -> GateOutcome:
        revision = project.current_revision()
        if revision is None:
            raise LookupError("no revision to verify")
        verify = self._verify or default_verify()
        report = await asyncio.to_thread(verify, revision, self._kernel, self._config)
        return GateOutcome(
            verdict=report.verdict,
            report=report.model_dump(mode="json"),
            feedback=feedback_for(report),
        )
