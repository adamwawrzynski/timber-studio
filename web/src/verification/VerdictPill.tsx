import { CircleCheck, CircleDashed, CircleQuestionMark, Clock, OctagonX, TriangleAlert } from "lucide-react";
import type { ComponentType } from "react";
import type { CheckStatus, Verdict } from "../api/types";
import { t } from "../i18n/t";
import "./verdict.css";

type Icon = ComponentType<{ size?: number; "aria-hidden"?: boolean }>;

// One shape per state + a text label + a tone: colour is never the only carrier (WEB-FRONTEND-035).
const VERDICT_LOOK: Record<Verdict | "stale" | "none", { Icon: Icon; tone: string }> = {
  PASS: { Icon: CircleCheck, tone: "pass" },
  REPAIR: { Icon: OctagonX, tone: "fail" },
  INCONCLUSIVE: { Icon: CircleQuestionMark, tone: "inconclusive" },
  stale: { Icon: Clock, tone: "stale" },
  none: { Icon: CircleDashed, tone: "not-evaluated" },
};

const CHECK_LOOK: Record<CheckStatus, { Icon: Icon; tone: string }> = {
  PASS: VERDICT_LOOK.PASS,
  FAIL: VERDICT_LOOK.REPAIR,
  WARNING: { Icon: TriangleAlert, tone: "warning" },
  NOT_EVALUATED: VERDICT_LOOK.none,
  INCONCLUSIVE: VERDICT_LOOK.INCONCLUSIVE,
  STALE: VERDICT_LOOK.stale,
};

/** `verdict` is a report verdict, "stale" (pass `revision` of the outdated report) or "none" (revision without a report). */
export function VerdictPill({ verdict, revision }: { verdict: Verdict | "stale" | "none"; revision?: number }) {
  const { Icon, tone } = VERDICT_LOOK[verdict];
  return (
    <span className={`status status--${tone}`}>
      <Icon size={16} aria-hidden={true} />
      <span>{t(`verdict.${verdict}`)}</span>
      {verdict === "stale" && revision !== undefined && (
        <>
          <s>{t("topbar.revision", { n: String(revision).padStart(2, "0") })}</s>
          <span className="sr-only">{t("verdict.stale.hint")}</span>
        </>
      )}
    </span>
  );
}

/** A per-check status as shape + label (same rule as the pill). */
export function CheckStatusBadge({ status }: { status: CheckStatus }) {
  const { Icon, tone } = CHECK_LOOK[status];
  return (
    <span className={`status status--${tone}`}>
      <Icon size={16} aria-hidden={true} />
      <span>{t(`check.status.${status}`)}</span>
    </span>
  );
}
