import { forwardRef } from "react";
import type { VerificationAnswer, VerificationReport } from "../api/types";
import { t } from "../i18n/t";
import { VerdictPill } from "../verification/VerdictPill";

const pad = (n: number) => String(n).padStart(2, "0");

/** Required checks that passed, out of all required checks. */
export function checkCounts(report: VerificationReport) {
  const required = report.checks.filter((c) => c.required);
  return { passed: required.filter((c) => c.status === "PASS").length, total: required.length };
}

/** One button: revision, verification chip (WEB-FRONTEND-034) and, for a current report, "3 of 4 checks". */
export const RevisionButton = forwardRef<
  HTMLButtonElement,
  { revisionNumber: number; verification?: VerificationAnswer | null; expanded: boolean; onClick: () => void }
>(function RevisionButton({ revisionNumber, verification, expanded, onClick }, ref) {
  const report = verification?.report ?? null;
  const counts = report && !verification?.stale ? checkCounts(report) : null;
  return (
    <button type="button" ref={ref} className="revbtn" aria-haspopup="dialog" aria-expanded={expanded} onClick={onClick}>
      <span className="revbtn__rev">{t("topbar.revision", { n: pad(revisionNumber) })}</span>
      {verification && (report === null ? <VerdictPill verdict="none" /> : verification.stale ? <VerdictPill verdict="stale" revision={report.revision_number} /> : <VerdictPill verdict={report.verdict} />)}
      {counts && <span className="revbtn__count">{t("revisions.checks", { passed: counts.passed, total: counts.total })}</span>}
    </button>
  );
});
