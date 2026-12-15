import { useId } from "react";
import type { RunView, StepView } from "../api/types";
import { stepDuration } from "../components/Chat/format";
import { StatusIcon } from "../components/Chat/StatusBadge";
import { t } from "../i18n/t";
import { PanelHeader } from "../inspector/PanelHeader";
import { RedactedText } from "../inspector/RedactedText";
import { redactString } from "../inspector/redact";
import { buildTrace, LANES, type TraceItem } from "./buildTrace";
import "./trace.css";

interface TraceViewProps {
  run: RunView;
  onOpenStep: (run: RunView, step: StepView, trigger: HTMLElement) => void;
  /** Revision items link to History only when this is supplied. */
  onOpenHistory?: (revisionNumber: number) => void;
  onBack: () => void;
  opener?: HTMLElement | null;
}

const text = (s: string) => <RedactedText text={redactString(s)} />;

function Item({ item, run, onOpenStep, onOpenHistory }: { item: TraceItem } & Pick<TraceViewProps, "run" | "onOpenStep" | "onOpenHistory">) {
  const body = (
    <>
      <StatusIcon status={item.status} />
      <span>{text(item.name)}</span>
      {item.detail && <span className="trace-item__detail">{text(item.detail)}</span>}
      {item.durationMs !== null && <span className="trace-item__detail">{stepDuration(item.durationMs)}</span>}
    </>
  );
  const step = item.stepId ? run.steps.find((s) => s.id === item.stepId) : undefined;
  return (
    <li>
      {step ? (
        <button type="button" className="trace-item" onClick={(e) => onOpenStep(run, step, e.currentTarget)}>
          {body}
        </button>
      ) : (
        <span className="trace-item">
          {body}
          {item.revisionNumber !== undefined && onOpenHistory && (
            <button type="button" className="pv-btn" onClick={() => onOpenHistory(item.revisionNumber!)}>
              {t("trace.openHistory")}
            </button>
          )}
        </span>
      )}
    </li>
  );
}

/** Swimlanes of one run, built only from its events, plus a text list for screen readers. */
export function TraceView({ run, onOpenStep, onOpenHistory, onBack, opener }: TraceViewProps) {
  const titleId = useId();
  const model = buildTrace(run.events);
  return (
    <section className="pv-panel" aria-labelledby={titleId}>
      <PanelHeader titleId={titleId} title={t("trace.title")} onBack={onBack} opener={opener} />
      <div className="trace-lanes">
        {LANES.map((lane) => (
          <section key={lane} className="trace-lane">
            <h3 className="trace-lane__name">{t(`trace.lane.${lane}`)}</h3>
            {model.lanes[lane].length === 0 ? (
              <p className="trace-lane__none">{t("trace.none")}</p>
            ) : (
              <ul className="trace-lane__items">
                {model.lanes[lane].map((item) => (
                  <Item key={item.seq} item={item} run={run} onOpenStep={onOpenStep} onOpenHistory={onOpenHistory} />
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>
      <ol className="sr-only" aria-label={t("trace.list")}>
        {model.items.map((item) => (
          <li key={item.seq}>
            {text(t("trace.listItem", { lane: t(`trace.lane.${item.lane}`), name: item.name, status: t(`status.${item.status}`) }) + (item.detail ? ` ${item.detail}` : ""))}
          </li>
        ))}
      </ol>
    </section>
  );
}
