import { ChevronRight, Code, ListChecks, MessageCircleQuestion, ShieldCheck, Sparkles, Wrench } from "lucide-react";
import type { ComponentType } from "react";
import type { StepKind, StepView } from "../../api/types";
import { t } from "../../i18n/t";
import { isVerificationStep, parseVerificationReport } from "../../verification/report";
import { VerdictPill } from "../../verification/VerdictPill";
import { summarize, stepDuration } from "./format";
import { StatusIcon } from "./StatusBadge";

export const KIND_ICON: Record<StepKind, ComponentType<{ size?: number; "aria-hidden"?: boolean }>> = {
  tool: Wrench,
  skill: Sparkles,
  code: Code,
  check: ShieldCheck,
  plan: ListChecks,
  ask: MessageCircleQuestion,
};

export function StepLine({ step, onOpen }: { step: StepView; onOpen: (trigger: HTMLElement) => void }) {
  // A line shows the verdict of its own report (history); it is never marked stale.
  const report = isVerificationStep(step) ? parseVerificationReport(step.output) : null;
  const Icon = KIND_ICON[step.kind];
  return (
    <li className="step" aria-live={step.status === "running" ? "polite" : undefined}>
      <button type="button" className="step__line" onClick={(e) => onOpen(e.currentTarget)}>
        <span className={`step__icon step__icon--${step.kind}${step.status === "error" ? " step__icon--error" : ""}`} title={t(`step.kind.${step.kind}`)}>
          {step.status === "running" ? <StatusIcon status="running" /> : <Icon size={14} aria-hidden={true} />}
          {step.status !== "running" && <span className="sr-only">{`${t(`step.kind.${step.kind}`)}, ${t(`status.${step.status}`)}`}</span>}
        </span>
        <span className="step__text">
          <code className="step__name">{step.name}</code> <span className="step__summary">{summarize(step.output)}</span>
        </span>
        {report && <VerdictPill verdict={report.verdict} />}
        <span className="step__duration">{stepDuration(step.durationMs)}</span>
        <ChevronRight size={16} aria-hidden={true} className="step__go" />
        <span className="sr-only">{t("step.openDetails")}</span>
      </button>
      {step.status === "error" && step.error && (
        <p role="alert" className="step__error">
          {step.error}
        </p>
      )}
    </li>
  );
}
