import { TreePine } from "lucide-react";
import type { ReactNode } from "react";
import type { ProjectSummary, VerificationAnswer } from "../api/types";
import { t } from "../i18n/t";
import { VerdictPill } from "../verification/VerdictPill";
import { ProjectMenu } from "./ProjectMenu";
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

export interface ProjectActions {
  id: string;
  list: () => Promise<ProjectSummary[]>;
  onOpen: (id: string) => void;
  onNew: () => void;
}

export function TopBar({
  projectName,
  revisionNumber,
  verification,
  projects,
  actions,
}: {
  projectName: string | null;
  revisionNumber: number | null;
  verification?: VerificationAnswer | null;
  projects?: ProjectActions;
  /** Buttons that open panels (Requirements, References, Settings); the `⋯` menu will replace them. */
  actions?: ReactNode;
}) {
  return (
    <header className="topbar">
      <div className="topbar__brand">
        <TreePine aria-hidden="true" size={20} strokeWidth={1.75} />
        <span className="topbar__logo">{t("app.title")}</span>
        {projectName && projects && <ProjectMenu currentId={projects.id} currentName={projectName} onList={projects.list} onOpen={projects.onOpen} onNew={projects.onNew} />}
        {projectName && !projects && <span className="topbar__project">{projectName}</span>}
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
      {actions && <div className="topbar__actions">{actions}</div>}
    </header>
  );
}
