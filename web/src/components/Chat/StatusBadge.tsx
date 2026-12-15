import { Ban, CircleCheck, LoaderCircle, OctagonX, TriangleAlert } from "lucide-react";
import type { ComponentType } from "react";
import { t } from "../../i18n/t";

export type BadgeStatus = "running" | "ok" | "error" | "cancelled" | "completed" | "failed" | "budget_exceeded";

// Shape (icon) + text label + colour: colour is never the only carrier of status.
const LOOK: Record<BadgeStatus, { Icon: ComponentType<{ size?: number; "aria-hidden"?: boolean; className?: string }>; tone: string }> = {
  running: { Icon: LoaderCircle, tone: "neutral" },
  ok: { Icon: CircleCheck, tone: "pass" },
  completed: { Icon: CircleCheck, tone: "pass" },
  error: { Icon: OctagonX, tone: "fail" },
  failed: { Icon: OctagonX, tone: "fail" },
  cancelled: { Icon: Ban, tone: "not-evaluated" },
  budget_exceeded: { Icon: TriangleAlert, tone: "warning" },
};

/** Icon-only status for dense rows; the label stays in the DOM for screen readers. */
export function StatusIcon({ status }: { status: BadgeStatus }) {
  const { Icon, tone } = LOOK[status];
  return (
    <span className={`status-icon status--${tone}`}>
      <Icon size={16} aria-hidden={true} className={status === "running" ? "status__spin" : undefined} />
      <span className="sr-only">{t(`status.${status}`)}</span>
    </span>
  );
}

export function StatusBadge({ status }: { status: BadgeStatus }) {
  const { Icon, tone } = LOOK[status];
  return (
    <span className={`status status--${tone}`}>
      <Icon size={16} aria-hidden={true} className={status === "running" ? "status__spin" : undefined} />
      <span>{t(`status.${status}`)}</span>
    </span>
  );
}
