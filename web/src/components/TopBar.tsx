import { TreePine } from "lucide-react";
import { type ReactNode, useCallback, useRef, useState } from "react";
import type { ProjectSummary, Revision, VerificationAnswer } from "../api/types";
import { t } from "../i18n/t";
import { MoreMenu, type MenuItem } from "../menu/MoreMenu";
import { RevisionButton } from "../revisions/RevisionButton";
import { RevisionPopover, type RevisionsApi } from "../revisions/RevisionPopover";
import { ProjectMenu } from "./ProjectMenu";
import "../revisions/revisions.css";
import "./TopBar.css";

const TABS = [
  { id: "design", label: "topbar.tab.design", available: true },
  { id: "assembly", label: "topbar.tab.assembly", available: true },
  { id: "analysis", label: "topbar.tab.analysis", available: false },
] as const;

const pad = (n: number) => String(n).padStart(2, "0");

export type TabId = (typeof TABS)[number]["id"];

export interface ProjectActions {
  id: string;
  list: () => Promise<ProjectSummary[]>;
  onOpen: (id: string) => void;
  onNew: () => void;
}

export interface RevisionActions {
  api: RevisionsApi;
  projectId: string;
  onRestored: (revision: Revision) => void;
  /** The "Open full history" link is rendered only when this is given (History panel, Phase 3.3). */
  onOpenHistory?: (opener: HTMLElement | null) => void;
}

export function TopBar({
  projectName,
  revisionNumber,
  verification,
  projects,
  actions,
  revisions,
  menuItems,
  exporter,
  tab: current = "design",
  onTab,
}: {
  projectName: string | null;
  revisionNumber: number | null;
  verification?: VerificationAnswer | null;
  projects?: ProjectActions;
  /** Buttons that open panels (Requirements, References, Settings); the `⋯` menu will replace them. */
  actions?: ReactNode;
  revisions?: RevisionActions;
  /** Entries of the `⋯` menu; the button is not rendered when there are none. */
  menuItems?: MenuItem[];
  /** The Export control (rendered next to the menu). */
  exporter?: ReactNode;
  /** The selected view; Analysis is not selectable yet. */
  tab?: TabId;
  onTab?: (tab: TabId) => void;
}) {
  const [open, setOpen] = useState(false);
  const [restored, setRestored] = useState("");
  const button = useRef<HTMLButtonElement>(null);
  const close = useCallback((refocus: boolean) => {
    setOpen(false);
    if (refocus) button.current?.focus();
  }, []);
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
            aria-selected={tab.id === current}
            aria-disabled={!tab.available}
            title={tab.available ? undefined : t("topbar.tab.unavailable")}
            className="topbar__tab"
            onClick={tab.available ? () => onTab?.(tab.id) : undefined}
          >
            {t(tab.label)}
          </button>
        ))}
      </div>
      {revisionNumber !== null && (
        <div className="topbar__revwrap">
          <span role="status" aria-label={t("topbar.verification")} className="topbar__verification">
            <RevisionButton ref={button} revisionNumber={revisionNumber} verification={verification} expanded={open} onClick={() => setOpen((o) => !o)} />
          </span>
          <span aria-live="polite" className="sr-only">
            {restored}
          </span>
          {open && revisions && (
            <RevisionPopover
              api={revisions.api}
              projectId={revisions.projectId}
              currentNumber={revisionNumber}
              verification={verification}
              onClose={close}
              onOpenHistory={
                revisions.onOpenHistory &&
                (() => {
                  close(false);
                  revisions.onOpenHistory?.(button.current);
                })
              }
              onRestored={(revision, from) => {
                revisions.onRestored(revision);
                setRestored(t("revisions.restored", { from: pad(from), to: pad(revision.number) }));
                close(true);
              }}
            />
          )}
        </div>
      )}
      {(actions || exporter || menuItems?.length) && (
        <div className="topbar__actions">
          {actions}
          {exporter}
          {menuItems && <MoreMenu items={menuItems} />}
        </div>
      )}
    </header>
  );
}
