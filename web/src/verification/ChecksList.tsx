import type { VerificationReport } from "../api/types";
import { t } from "../i18n/t";
import { CheckStatusBadge, VerdictPill } from "./VerdictPill";

/** Details-tab section for a verification step: report revision, verdict, summary and one item per check. */
export function ChecksList({ report }: { report: VerificationReport }) {
  return (
    <>
      <dl className="drawer__facts">
        <dt>{t("drawer.revision")}</dt>
        <dd>{t("topbar.revision", { n: String(report.revision_number).padStart(2, "0") })}</dd>
        <dt>{t("drawer.verdict")}</dt>
        <dd>
          <VerdictPill verdict={report.verdict} />
        </dd>
      </dl>
      <p>{report.summary}</p>
      <h3>{t("drawer.checks")}</h3>
      <ol className="checks">
        {report.checks.map((c) => (
          <li key={c.check_id} className="check">
            <div className="check__head">
              <code className="check__id">{c.check_id}</code>
              <CheckStatusBadge status={c.status} />
              {c.required && <span className="check__required">{t("check.required")}</span>}
            </div>
            <p className="check__message">{c.message}</p>
            {c.part_ids.length > 0 && <span className="check__parts">{c.part_ids.join(", ")}</span>}
          </li>
        ))}
      </ol>
    </>
  );
}
