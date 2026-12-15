import { ChevronDown, ChevronRight } from "lucide-react";
import { Fragment, useState } from "react";
import type { RunView, StepView } from "../../api/types";
import { t } from "../../i18n/t";
import { AssistantMessage } from "./AssistantMessage";
import { groupPhases, phaseDuration, runDuration, type Phase } from "./format";
import { StatusBadge, StatusIcon } from "./StatusBadge";
import { StepLine } from "./StepLine";

/** Open state that follows `auto` (running/failed open, done closed) until the user toggles it. */
function useCollapsible(auto: boolean) {
  const [manual, setManual] = useState<boolean | null>(null);
  const open = manual ?? auto;
  return { open, toggle: () => setManual(!open) };
}

function PhaseSection({ phase, index, run, orphans, onOpenStep }: { phase: Phase; index: number; run: RunView; orphans: RunView["revisions"]; onOpenStep: (step: StepView, trigger: HTMLElement) => void }) {
  const { open, toggle } = useCollapsible(phase.status !== "ok"); // failures and the current phase stay expanded
  const Chevron = open ? ChevronDown : ChevronRight;
  const revisionLine = (r: RunView["revisions"][number]) => (
    <li key={r.id} className="run__revision">
      {t("run.revision", { n: String(r.number).padStart(2, "0") })}
    </li>
  );
  return (
    <section className="phase">
      <button type="button" className="phase__header" aria-expanded={open} onClick={toggle}>
        <Chevron size={16} aria-hidden={true} />
        <StatusIcon status={phase.status} />
        <b className="phase__name">{`${index + 1} ${t(`phase.${phase.key}`)}`}</b>
        <span className="phase__count">{t("phase.steps", { n: phase.steps.length })}</span>
        <span className="step__duration">{phaseDuration(phase)}</span>
      </button>
      <ol className="phase__steps" hidden={!open}>
        {phase.steps.map((step) => (
          <Fragment key={step.id}>
            <StepLine step={step} onOpen={(trigger) => onOpenStep(step, trigger)} />
            {run.revisions.filter((r) => r.stepId === step.id).map(revisionLine)}
          </Fragment>
        ))}
        {orphans.map(revisionLine)}
      </ol>
    </section>
  );
}

export function RunCard({ run, number, onOpenStep }: { run: RunView; number: number; onOpenStep: (step: StepView, trigger: HTMLElement) => void }) {
  const { open, toggle } = useCollapsible(run.status === "running" || run.status === "failed");
  const phases = groupPhases(run.steps);
  const stepIds = new Set(run.steps.map((s) => s.id));
  const orphans = run.revisions.filter((r) => !stepIds.has(r.stepId)); // shown after the last phase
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
            <PhaseSection key={`${phase.key}-${phase.steps[0]?.id}`} phase={phase} index={i} run={run} orphans={i === phases.length - 1 ? orphans : []} onOpenStep={onOpenStep} />
          ))}
        </div>
        {run.status === "failed" && run.error && (
          <p role="alert" className="run__error">
            {run.error}
          </p>
        )}
      </article>
      <AssistantMessage run={run} />
    </div>
  );
}
