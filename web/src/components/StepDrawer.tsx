import { X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { AgentEvent, RunView, StepView } from "../api/types";
import { t } from "../i18n/t";
import { ChecksList } from "../verification/ChecksList";
import { parseVerificationReport, isVerificationStep } from "../verification/report";
import { stepDuration } from "./Chat/format";
import { StatusBadge } from "./Chat/StatusBadge";
import "./StepDrawer.css";

const json = (value: unknown) => JSON.stringify(value, null, 2);
const stepIdOf = (e: AgentEvent) => (e.payload as { step_id?: string }).step_id;

const str = (v: unknown): string | null => (typeof v === "string" && v !== "" ? v : null);

/** Parts a step relates to: those of the revision it created, else the ids named in its output or input. */
function relatedPartIds(step: StepView, revisions: RunView["revisions"]): string[] {
  const created = revisions.find((r) => r.stepId === step.id);
  if (created) return created.partsChanged;
  const ids = step.output?.part_ids;
  return Array.isArray(ids) ? ids.filter((x): x is string => typeof x === "string") : [step.output?.part_id, step.input.part_id].flatMap((x) => str(x) ?? []);
}

interface DrawerProps {
  step: StepView;
  events: AgentEvent[];
  trigger: HTMLElement | null;
  onClose: () => void;
  runId?: string;
  /** Recorded decisions of the run: the "Why" section reads from them (hidden when the step has none). */
  decisions?: RunView["decisions"];
  revisions?: RunView["revisions"];
  /** Ids of the parts in the displayed revision; "Show in 3D" needs one of them. */
  partIds?: string[];
  onShowIn3D?: (partId: string) => void;
  /** Rendered only when supplied (Phase 4 views). */
  onOpenTrace?: (runId: string, stepId: string) => void;
  onOpenInspector?: (runId: string, stepId: string) => void;
}

function TextSection({ title, text }: { title: string; text: string | null }) {
  return text === null ? null : (
    <>
      <h3>{title}</h3>
      <pre>{text}</pre>
    </>
  );
}

/** Non-modal dialog over the right side of the viewport. `trigger` is the step line to refocus on close. */
export function StepDrawer({ step, events, trigger, onClose, runId, decisions, revisions = [], partIds = [], onShowIn3D, onOpenTrace, onOpenInspector }: DrawerProps) {
  const why = step.decisionId ? decisions?.[step.decisionId]?.text : undefined;
  const target = onShowIn3D ? relatedPartIds(step, revisions).find((id) => partIds.includes(id)) : undefined;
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
            {(target !== undefined || (runId && (onOpenTrace || onOpenInspector))) && (
              <div className="drawer__shortcuts">
                {target !== undefined && (
                  <button type="button" onClick={() => onShowIn3D?.(target)}>
                    {t("drawer.show3d")}
                  </button>
                )}
                {runId && onOpenTrace && (
                  <button type="button" onClick={() => onOpenTrace(runId, step.id)}>
                    {t("drawer.openTrace")}
                  </button>
                )}
                {runId && onOpenInspector && (
                  <button type="button" onClick={() => onOpenInspector(runId, step.id)}>
                    {t("drawer.inspector")}
                  </button>
                )}
              </div>
            )}
            {why && (
              <>
                <h3>{t("drawer.why")}</h3>
                <p className="drawer__why">{why}</p>
              </>
            )}
            {report && <ChecksList report={report} />}
            {step.kind === "code" && <TextSection title={t("drawer.code")} text={str(step.input.code)} />}
            {step.kind === "code" && <TextSection title={t("drawer.diff")} text={str(step.output?.diff)} />}
            {step.kind === "skill" && <TextSection title={t("drawer.excerpt")} text={str(step.output?.excerpt)} />}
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
