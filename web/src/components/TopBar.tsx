import { TreePine } from "lucide-react";
import type { VerificationAnswer } from "../api/types";
import { t } from "../i18n/t";
import { VerdictPill } from "../verification/VerdictPill";
import "./TopBar.css";

const TABS = [
  { id: "design", label: "topbar.tab.design", available: true },
  { id: "assembly", label: "topbar.tab.assembly", available: false },
  { id: "analysis", label: "topbar.tab.analysis", available: false },
] as const;

const pad = (n: number) => String(n).padStart(2, "0");

function VerificationChip({ answer }: { answer: VerificationAnswer }) {
  const { report } = answer;
  if (report === null) return <VerdictPill verdict="none" />;
  return answer.stale ? <VerdictPill verdict="stale" revision={report.revision_number} /> : <VerdictPill verdict={report.verdict} />;
}

export function TopBar({
  projectName,
  revisionNumber,
  verification,
}: {
  projectName: string | null;
  revisionNumber: number | null;
  verification?: VerificationAnswer | null;
}) {
  return (
    <header className="topbar">
      <div className="topbar__brand">
        <TreePine aria-hidden="true" size={20} strokeWidth={1.75} />
        <span className="topbar__logo">{t("app.title")}</span>
        {projectName && <span className="topbar__project">{projectName}</span>}
      </div>
      <div role="tablist" aria-label={t("topbar.tabs")} className="topbar__tabs">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={tab.available}
            aria-disabled={!tab.available}
            title={tab.available ? undefined : t("topbar.tab.unavailable")}
            className="topbar__tab"
          >
            {t(tab.label)}
          </button>
        ))}
      </div>
      {revisionNumber !== null && (
        <span className="topbar__revision">{t("topbar.revision", { n: pad(revisionNumber) })}</span>
      )}
      {revisionNumber !== null && (
        <span role="status" aria-label={t("topbar.verification")} className="topbar__verification">
          {verification && <VerificationChip answer={verification} />}
        </span>
      )}
    </header>
  );
}
