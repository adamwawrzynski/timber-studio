import type { StepView } from "../../api/types";
import { summarize, stepDuration } from "./format";
import { StatusBadge } from "./StatusBadge";

export function StepLine({ step, onOpen }: { step: StepView; onOpen: (trigger: HTMLElement) => void }) {
  return (
    <li className="step" aria-live={step.status === "running" ? "polite" : undefined}>
      <button type="button" className="step__line" onClick={(e) => onOpen(e.currentTarget)}>
        <code className="step__name">{step.name}</code>
        <span className="step__summary">{summarize(step.output)}</span>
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
