import { X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { AgentEvent, StepView } from "../api/types";
import { t } from "../i18n/t";
import { ChecksList } from "../verification/ChecksList";
import { parseVerificationReport, isVerificationStep } from "../verification/report";
import { stepDuration } from "./Chat/format";
import { StatusBadge } from "./Chat/StatusBadge";
import "./StepDrawer.css";

const json = (value: unknown) => JSON.stringify(value, null, 2);
const stepIdOf = (e: AgentEvent) => (e.payload as { step_id?: string }).step_id;

/** Non-modal dialog over the right side of the viewport. `trigger` is the step line to refocus on close. */
export function StepDrawer({ step, events, trigger, onClose }: { step: StepView; events: AgentEvent[]; trigger: HTMLElement | null; onClose: () => void }) {
  const [tab, setTab] = useState<"details" | "raw">("details");
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const report = isVerificationStep(step) ? parseVerificationReport(step.output) : null;

  useEffect(() => {
    panel.current?.focus();
    return () => trigger?.focus();
  }, [trigger]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div role="dialog" aria-labelledby={titleId} tabIndex={-1} ref={panel} className="drawer">
      <div className="drawer__header">
        <h2 id={titleId} className="drawer__title">
          {t("drawer.title")}
        </h2>
        <button type="button" aria-label={t("drawer.close")} className="drawer__close" onClick={onClose}>
          <X size={18} aria-hidden={true} />
        </button>
      </div>
      <p className="drawer__step">
        <code>{step.name}</code> · {step.kind}
      </p>
      <div role="tablist" className="drawer__tabs">
        {(["details", "raw"] as const).map((id) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} className="drawer__tab" onClick={() => setTab(id)}>
            {t(`drawer.${id}`)}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="drawer__panel">
        {tab === "details" ? (
          <>
            <dl className="drawer__facts">
              <dt>{t("drawer.status")}</dt>
              <dd>
                <StatusBadge status={step.status} />
              </dd>
              <dt>{t("drawer.duration")}</dt>
              <dd>{stepDuration(step.durationMs)}</dd>
            </dl>
            {report && <ChecksList report={report} />}
            <h3>{t("drawer.input")}</h3>
            <pre>{json(step.input)}</pre>
            <h3>{t("drawer.output")}</h3>
            <pre>{json(step.output)}</pre>
            {step.error && (
              <>
                <h3>{t("drawer.error")}</h3>
                <pre>{step.error}</pre>
              </>
            )}
          </>
        ) : (
          <pre>{json(events.filter((e) => stepIdOf(e) === step.id))}</pre>
        )}
      </div>
    </div>
  );
}
