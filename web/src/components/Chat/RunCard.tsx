import { Fragment } from "react";
import type { RunView, StepView } from "../../api/types";
import { t } from "../../i18n/t";
import { AssistantMessage } from "./AssistantMessage";
import { runDuration } from "./format";
import { StatusBadge } from "./StatusBadge";
import { StepLine } from "./StepLine";

export function RunCard({ run, number, onOpenStep }: { run: RunView; number: number; onOpenStep: (step: StepView, trigger: HTMLElement) => void }) {
  const stepIds = new Set(run.steps.map((s) => s.id));
  const revisionLine = (r: RunView["revisions"][number]) => (
    <li key={r.id} className="run__revision">
      {t("run.revision", { n: String(r.number).padStart(2, "0") })}
    </li>
  );
  return (
    <article className="run">
      <div className="run__header">
        <h3 className="run__title">{t("run.title", { n: number })}</h3>
        <StatusBadge status={run.status} />
        <span className="run__duration">{runDuration(run)}</span>
      </div>
      <ol className="run__steps">
        {run.steps.map((step) => (
          <Fragment key={step.id}>
            <StepLine step={step} onOpen={(trigger) => onOpenStep(step, trigger)} />
            {run.revisions.filter((r) => r.stepId === step.id).map(revisionLine)}
          </Fragment>
        ))}
        {run.revisions.filter((r) => !stepIds.has(r.stepId)).map(revisionLine)}
      </ol>
      <AssistantMessage run={run} />
      {run.status === "failed" && run.error && (
        <p role="alert" className="run__error">
          {run.error}
        </p>
      )}
    </article>
  );
}
