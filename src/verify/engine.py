"""verify_revision: the synchronous, deterministic verification engine (VERIFY-003..007).

No agent, LLM or network imports: no model output can influence a verdict.
"""

from src.domain.models import Revision
from src.geometry.kernel import (
    BuiltModel,
    GeometryError,
    GeometryKernel,
    KernelUnavailable,
)
from src.verify import checks as c
from src.verify import design_checks as dc
from src.verify.models import (
    CheckResult,
    CheckStatus,
    VerificationReport,
    VerifyConfig,
    decide,
    summarize,
)


def _required(check_id: str, cfg: VerifyConfig) -> bool:
    if check_id == c.DIMENSIONS:
        return bool(
            cfg.dimension_targets
        )  # without targets it is an informational NOT_EVALUATED
    return check_id not in c.PURE_CHECKS


def _blocked(
    blocker: str, ids: tuple[str, ...], cfg: VerifyConfig
) -> list[CheckResult]:
    return [c.not_evaluated(i, blocker, _required(i, cfg)) for i in ids]


def _kernel_checks(
    revision: Revision, model: BuiltModel, kernel: GeometryKernel, cfg: VerifyConfig
) -> list[CheckResult]:
    parts = revision.parts
    runs = {
        c.GEOMETRY: lambda: c.geometry_validity(model, parts),
        c.INTERFERENCE: lambda: c.part_interference(model, parts, cfg),
        c.CONNECTIVITY: lambda: c.connectivity(model, parts, cfg),
        c.JOINTS: lambda: dc.joint_validity(kernel, parts, cfg),
        c.FASTENING: lambda: dc.fastening(model, parts, cfg),
        c.DIMENSIONS: lambda: dc.external_dimensions(model, parts, cfg),
    }
    out: list[CheckResult] = []
    for check_id, run in runs.items():
        out.append(c.contained(check_id, run, KernelUnavailable))
        if (
            out[0].status is CheckStatus.FAIL
        ):  # an invalid solid makes the later numbers meaningless
            return [*out, *_blocked(c.GEOMETRY, c.KERNEL_CHECKS[len(out) :], cfg)]
    return out


def verify_revision(
    revision: Revision, kernel: GeometryKernel, config: VerifyConfig | None = None
) -> VerificationReport:
    cfg = config or VerifyConfig()
    schema = c.schema_validity(revision.parts)
    if schema.status is CheckStatus.FAIL:
        rest = _blocked(c.SCHEMA, (*c.KERNEL_CHECKS, *c.PURE_CHECKS), cfg)
    else:
        try:
            rest = _kernel_checks(revision, kernel.build(revision.parts), kernel, cfg)
        except GeometryError as e:
            failed = c.result(
                c.GEOMETRY,
                CheckStatus.FAIL,
                f"{e.part_id} could not be built",
                [e.part_id],
            )
            rest = [failed, *_blocked(c.GEOMETRY, c.KERNEL_CHECKS[1:], cfg)]
        except KernelUnavailable:
            rest = [
                c.result(
                    i,
                    CheckStatus.INCONCLUSIVE,
                    "geometry kernel unavailable",
                    required=_required(i, cfg),
                )
                for i in c.KERNEL_CHECKS
            ]
        except Exception as e:  # noqa: BLE001 - a crashing kernel is contained; only its class name leaves
            rest = [
                c.result(
                    i,
                    CheckStatus.INCONCLUSIVE,
                    type(e).__name__,
                    required=_required(i, cfg),
                )
                for i in c.KERNEL_CHECKS
            ]
        rest += [
            c.contained(
                c.STOCK, lambda: dc.stock_fit(revision.parts, cfg), KernelUnavailable
            ),
            c.contained(
                c.TOOLS, lambda: dc.tool_access(revision.parts, cfg), KernelUnavailable
            ),
        ]
    checks = [schema, *rest, *c.placeholders()]
    verdict = decide(checks)
    return VerificationReport(
        revision_id=revision.id,
        revision_number=revision.number,
        verdict=verdict,
        summary=summarize(verdict, checks),
        checks=checks,
    )
