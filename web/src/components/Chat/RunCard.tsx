import { ChevronDown, ChevronRight, ShieldAlert, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { RunView, StepKind, StepView } from "../../api/types";
import { t } from "../../i18n/t";
import { AssistantMessage } from "./AssistantMessage";
import { groupPhases, phaseDuration, phaseSummary, runDuration, type Phase } from "./format";
import { StatusBadge, StatusIcon } from "./StatusBadge";
import { isVerificationStep, parseVerificationReport } from "../../verification/report";
import { KIND_ICON, StepLine } from "./StepLine";

/** Open state that follows `auto` (running/failed open, done closed) until the user toggles it. */
function useCollapsible(auto: boolean) {
  const [manual, setManual] = useState<boolean | null>(null);
  const open = manual ?? auto;
  return { open, toggle: () => setManual(!open) };
}

const KINDS: StepKind[] = ["skill", "tool", "code", "check", "plan", "ask"];

function PhaseSection({ phase, index, current, decisions, onOpenStep }: { phase: Phase; index: number; current: boolean; decisions: RunView["decisions"]; onOpenStep: (step: StepView, trigger: HTMLElement) => void }) {
  const { open, toggle } = useCollapsible(phase.status !== "ok" || current); // failures and the current phase stay expanded
  const used = KINDS.filter((k) => phase.steps.some((s) => s.kind === k));
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <section className="phase">
      <button type="button" className="phase__header" aria-expanded={open} onClick={toggle}>
        <Chevron size={16} aria-hidden={true} />
        <StatusIcon status={phase.status} />
        <b className="phase__name">{`${index + 1} ${t(`phase.${phase.key}`)}`}</b>
        <span className="phase__kinds">
          {used.map((k) => {
            const Icon = KIND_ICON[k];
            return (
              <span key={k} className="phase__kind">
                <Icon size={14} aria-hidden={true} />
                <span className="sr-only">{t(`step.kind.${k}`)}</span>
              </span>
            );
          })}
        </span>
        <span className="phase__summary">{phaseSummary(phase, decisions)}</span>
        <span className="step__duration">{phaseDuration(phase)}</span>
      </button>
      <ol className="phase__steps" hidden={!open}>
        {phase.steps.map((step) => (
          <StepLine key={step.id} step={step} onOpen={(trigger) => onOpenStep(step, trigger)} />
        ))}
      </ol>
    </section>
  );
}

function RunLegend() {
  return (
    <ul className="run__legend" aria-label={t("run.legend")}>
      {KINDS.map((k) => {
        const Icon = KIND_ICON[k];
        return (
          <li key={k}>
            <Icon size={14} aria-hidden={true} />
            {t(`step.kind.${k}`)}
          </li>
        );
      })}
    </ul>
  );
}

/** "Verified" only when the run's latest gate report says PASS (never inferred); strength is never claimed. */
function RunOutcome({ run }: { run: RunView }) {
  if (run.status === "running") return null;
  const report = parseVerificationReport(run.steps.filter(isVerificationStep).at(-1)?.output);
  const strengthRun = report?.checks.some((c) => c.check_id.includes("strength") && c.status !== "NOT_EVALUATED") ?? false;
  const noStrength = run.revisions.length > 0 && !strengthRun;
  if (!report && !noStrength) return null;
  const verified = report?.verdict === "PASS" && !report.stale;
  const Icon = verified ? ShieldCheck : ShieldAlert;
  return (
    <p className="run__outcome">
      {report && (
        <span className="run__verified">
          <Icon size={16} aria-hidden={true} />
          {t(verified ? "run.verified" : "run.notFullyVerified")}
        </span>
      )}
      {noStrength && <span className="run__strength">{t("run.noStrength")}</span>}
    </p>
  );
}

export function RunCard({ run, number, onOpenStep, onViewTrace }: { run: RunView; number: number; onOpenStep: (step: StepView, trigger: HTMLElement) => void; onViewTrace?: (runId: string) => void }) {
  const { open, toggle } = useCollapsible(run.status === "running" || run.status === "failed");
  const phases = groupPhases(run.steps);
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <div className="run-block">
      <article className="run">
        <div className="run__header">
          <h3 className="run__title">
            <button type="button" className="run__toggle" aria-expanded={open} onClick={toggle}>
              <Chevron size={16} aria-hidden={true} />
              {t("run.title", { n: number })}
            </button>
          </h3>
          <StatusBadge status={run.status} />
          <span className="run__duration">{runDuration(run)}</span>
        </div>
        <div className="run__body" hidden={!open}>
          {phases.map((phase, i) => (
            <PhaseSection key={`${phase.key}-${phase.steps[0]?.id}`} phase={phase} index={i} current={run.status === "running" && i === phases.length - 1} decisions={run.decisions} onOpenStep={onOpenStep} />
          ))}
          <div className="run__footer">
            <RunLegend />
            {onViewTrace && (
              <button type="button" className="run__trace" onClick={() => onViewTrace(run.runId)}>
                {t("run.viewTrace")}
              </button>
            )}
          </div>
        </div>
        {run.status === "failed" && run.error && (
          <p role="alert" className="run__error">
            {run.error}
          </p>
        )}
      </article>
      <AssistantMessage run={run} />
      <RunOutcome run={run} />
    </div>
  );
}
