"""VERIFY-009.S1-S3: the agent-callable verify_design tool."""

from typing import Any

import pytest

from src.agent.builtin_tools import default_tools
from src.agent.loop import run_agent
from src.agent.ports import NewPart
from src.agent.testing import EventRecorder, InMemoryProjectState
from src.agent.tools import ToolContext
from src.agent.types import ToolCall
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.models import (
    CheckResult,
    CheckStatus,
    Verdict,
    VerificationReport,
    VerifyConfig,
)
from src.verify.tool import verify_design_tool
from tests.agent_fakes import FakeProvider, turn


def _fake_verify(revision: Any, kernel: Any, config: Any) -> VerificationReport:
    return VerificationReport(
        revision_id=revision.id,
        revision_number=revision.number,
        verdict=Verdict.PASS,
        summary="PASS - fake",
        checks=[
            CheckResult(
                check_id="schema_validity",
                status=CheckStatus.PASS,
                required=True,
                message="ok",
            )
        ],
    )


def _box(x: float) -> NewPart:
    return NewPart(
        name="b",
        size_mm=[100, 100, 100],
        position_mm=[x, 0, 0],
        material="oak",
        color="#aa8855",
    )


@pytest.mark.requirement("VERIFY-009.S1")
@pytest.mark.anyio
async def test_tool_reports_on_the_current_design() -> None:
    project = InMemoryProjectState()
    project.add_part(_box(0), run_id="r1", summary="a")
    project.add_part(_box(50), run_id="r1", summary="b")  # overlaps a
    tool = verify_design_tool(CadQueryKernel(), VerifyConfig())
    output = await tool.run(tool.input_model(), ToolContext(project, "r1"))
    report = VerificationReport.model_validate(output)
    assert report.verdict == Verdict.REPAIR
    overlap = next(c for c in report.checks if c.check_id == "part_interference")
    assert overlap.status == CheckStatus.FAIL


@pytest.mark.requirement("VERIFY-009.S2")
@pytest.mark.anyio
async def test_tool_is_read_only() -> None:
    tools = [
        *default_tools(),
        verify_design_tool(None, VerifyConfig(), verify=_fake_verify),
    ]  # type: ignore[arg-type]
    box = _box(0).model_dump()
    provider = FakeProvider(
        [
            turn("", ToolCall("c1", "add_part", box)),
            turn("", ToolCall("c2", "verify_design", {})),
            turn("done"),
        ]
    )
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="go",
        provider=provider,
        tools=tools,
        project=InMemoryProjectState(),
        emit=emit,
    )
    assert emit.types.count("revision.created") == 1
    verify_step = [p for t, p in emit.events if t == "step.finished"][-1]
    assert verify_step["status"] == "ok"
    assert verify_step["output"]["verdict"] == "PASS"


@pytest.mark.requirement("VERIFY-009.S3")
@pytest.mark.anyio
async def test_tool_errors_on_an_empty_project() -> None:
    tools = [verify_design_tool(None, VerifyConfig(), verify=_fake_verify)]  # type: ignore[arg-type]
    provider = FakeProvider([turn("", ToolCall("c1", "verify_design", {})), turn("ok")])
    emit = EventRecorder()
    await run_agent(
        run_id="r1",
        project_id="p1",
        user_message="go",
        provider=provider,
        tools=tools,
        project=InMemoryProjectState(),
        emit=emit,
    )
    finished = next(p for t, p in emit.events if t == "step.finished")
    assert (finished["status"], finished["error"]) == ("error", "no revision to verify")
