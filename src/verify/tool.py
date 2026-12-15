"""verify_design: lets the model self-check before it answers (the gate still has the last word)."""

import asyncio
from typing import Any

from pydantic import BaseModel

from src.agent.tools import Tool, ToolContext
from src.geometry.kernel import GeometryKernel
from src.verify.gate import Verify, default_verify
from src.verify.guidance import guidance_for
from src.verify.models import CheckStatus, VerifyConfig

_ADVISE = {CheckStatus.FAIL, CheckStatus.INCONCLUSIVE, CheckStatus.WARNING}


class _NoInput(BaseModel):
    pass


def verify_design_tool(
    kernel: GeometryKernel, config: VerifyConfig, verify: Verify | None = None
) -> Tool:
    async def run(args: _NoInput, ctx: ToolContext) -> dict[str, Any]:
        revision = ctx.project.current_revision()
        if revision is None:
            raise LookupError("no revision to verify")
        report = await asyncio.to_thread(
            verify or default_verify(), revision, kernel, config
        )
        out = report.model_dump(mode="json")
        # Unlike the gate, this advisory tool also explains non-blocking warnings.
        if guidance := guidance_for(c for c in report.checks if c.status in _ADVISE):
            out["how_to_fix"] = guidance
        return out

    return Tool(
        "verify_design",
        "Run the independent verification checks on the current design.",
        _NoInput,
        run,
        phase="verify",
    )
