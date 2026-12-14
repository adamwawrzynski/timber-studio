"""VERIFY-010.S9: the real VerificationGate builds feedback from failing checks."""

import pytest

from src.agent.ports import NewPart
from src.agent.testing import InMemoryProjectState
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.gate import VerificationGate
from src.verify.models import Verdict, VerificationReport, VerifyConfig


def _box(name: str, x: float) -> NewPart:
    return NewPart(
        name=name,
        size_mm=[100, 100, 100],
        position_mm=[x, 0, 0],
        material="oak",
        color="#aa8855",
    )


@pytest.mark.requirement("VERIFY-010.S9")
@pytest.mark.anyio
async def test_real_gate_builds_feedback_from_failing_checks() -> None:
    project = InMemoryProjectState()
    project.add_part(_box("a", 0), run_id="r1", summary="a")
    project.add_part(_box("b", 50), run_id="r1", summary="b")  # overlaps a
    gate = VerificationGate(CadQueryKernel(), VerifyConfig())
    outcome = await gate.check(project)
    assert outcome.verdict == Verdict.REPAIR
    assert VerificationReport.model_validate(outcome.report).verdict == Verdict.REPAIR
    assert any(
        line.startswith("part_interference: FAIL")
        for line in outcome.feedback.splitlines()
    )
