import type { StepView } from "../../api/types";
import { isVerificationStep, parseVerificationReport } from "../../verification/report";
import { VerdictPill } from "../../verification/VerdictPill";
import { summarize, stepDuration } from "./format";
import { StatusBadge } from "./StatusBadge";

export function StepLine({ step, onOpen }: { step: StepView; onOpen: (trigger: HTMLElement) => void }) {
  // A line shows the verdict of its own report (history); it is never marked stale.
  const report = isVerificationStep(step) ? parseVerificationReport(step.output) : null;
  return (
    <li className="step" aria-live={step.status === "running" ? "polite" : undefined}>
      <button type="button" className="step__line" onClick={(e) => onOpen(e.currentTarget)}>
        <code className="step__name">{step.name}</code>
        <span className="step__summary">{summarize(step.output)}</span>
        {report && <VerdictPill verdict={report.verdict} />}
        <span className="step__duration">{stepDuration(step.durationMs)}</span>
        <StatusBadge status={step.status} />
      </button>
      {step.status === "error" && step.error && (
        <p role="alert" className="step__error">
          {step.error}
        </p>
      )}
    </li>
  );
}
