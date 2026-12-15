import { useCallback, useMemo, useRef, useState } from "react";
import type { Config, RunView, StepView } from "./api/types";
import { BudgetCallout } from "./components/Chat/states/BudgetCallout";
import { ConnectionLostCallout } from "./components/Chat/states/ConnectionLostCallout";
import { NoKeyCallout } from "./components/Chat/states/NoKeyCallout";
import { ReconnectingBanner } from "./components/Chat/states/ReconnectingBanner";
import { composerDisabled } from "./components/Chat/states/config";
import { Chat } from "./components/Chat/Chat";
import type { RunFeed, UseRunFeed } from "./components/Chat/types";
import { StepDrawer } from "./components/StepDrawer";
import { TopBar, type TabId } from "./components/TopBar";
import { t } from "./i18n/t";
import { foldEvents } from "./state/runReducer";
import { type ProjectApi, useProject } from "./state/useProject";
import { useRunStream } from "./state/useRunStream";
import { answerQuestion, getAssembly, getConfig, getRevisionDiff, getRevision, getRevisionVerification, getVerification, listRevisions, lockPart, restoreRevision } from "./api/client";
import { AssemblyDock } from "./assembly/AssemblyDock";
import { type AssemblyApi, useAssemblyView } from "./assembly/useAssemblyView";
import { AskCard, previewOfRun, type AskApi } from "./ask/AskCard";
import { LockSuggestion } from "./parts/LockSuggestion";
import { PartsLayer } from "./parts/PartsLayer";
import { suggestLocks } from "./parts/suggestLocks";
import { HistoryPanel, type HistoryApi } from "./history/HistoryPanel";
import type { OverlayPart } from "./history/overlay";
import { useVerification, type VerificationApi } from "./verification/useVerification";
import { InspectorView } from "./inspector/InspectorView";
import { TraceView } from "./trace/TraceView";
import { Viewport } from "./viewport/Viewport";
import { ExportButton } from "./menu/ExportButton";
import type { MenuItem } from "./menu/MoreMenu";
import { pruneSelection } from "./viewport/pruneSelection";
import { ReferencesButton } from "./references/ReferencesButton";
import { ReferencesPanel } from "./references/ReferencesPanel";
import { type ReferencesApi, referencesApi } from "./references/api";
import { useReferences } from "./references/useReferences";
import { RequirementsButton } from "./requirements/RequirementsButton";
import { RequirementsPanel } from "./requirements/RequirementsPanel";
import { RequirementsToast } from "./requirements/RequirementsToast";
import { type RequirementsApi, requirementsApi } from "./requirements/api";
import { useRequirements } from "./requirements/useRequirements";
import { ApprovalCallout } from "./settings/ApprovalCallout";
import { BudgetMeter } from "./settings/BudgetMeter";
import { LiveAgentOffNotice } from "./settings/LiveAgentOffNotice";
import { SettingsButton } from "./settings/SettingsButton";
import { SettingsPanel } from "./settings/SettingsPanel";
import { type SettingsApi, settingsApi } from "./settings/api";
import { needsApproval } from "./settings/approval";
import { toolCallsUsed } from "./settings/budget";
import { raiseLimitThenContinue } from "./settings/raise";
import { useSettings } from "./settings/useSettings";
import "./App.css";

/** Live feed of one run: folds the stored events, then follows the SSE stream when the run is still running. */
const useStreamFeed: UseRunFeed = ({ runId, initialEvents, follow }) => {
  const [initial] = useState(() => foldEvents(runId, initialEvents));
  const stream = useRunStream(follow ? runId : null, initial);
  return { run: stream.run ?? initial, streamStatus: stream.streamStatus, retry: stream.retryNow, stayOffline: stream.stayOffline };
};

const realVerification: VerificationApi = { getVerification };
const realAssembly: AssemblyApi = { getAssembly };

/** Revision history, part locks and question answers (add-revision-popover, add-part-lock, add-furniture-tools). */
export type ActionsApi = HistoryApi & AskApi & { lockPart: typeof lockPart };
const realActions: ActionsApi = { listRevisions, restoreRevision, getRevisionDiff, getRevisionVerification, getRevision, lockPart, answerQuestion };

interface AppProps {
  api?: ProjectApi;
  storage?: Pick<Storage, "getItem" | "setItem" | "removeItem">;
  /** Opens this project instead of starting a clean one (tests; a future router). */
  projectId?: string;
  useRunFeed?: UseRunFeed;
  verificationApi?: VerificationApi;
  requirementsApi?: RequirementsApi;
  referencesApi?: ReferencesApi;
  settingsApi?: SettingsApi;
  actionsApi?: ActionsApi;
  assemblyApi?: AssemblyApi;
}

export default function App({ api, storage, projectId, useRunFeed = useStreamFeed, verificationApi = realVerification, requirementsApi: reqApi = requirementsApi, referencesApi: refApi = referencesApi, settingsApi: setApi = settingsApi, actionsApi = realActions, assemblyApi = realAssembly }: AppProps) {
  const p = useProject(api, storage, projectId);
  const verification = useVerification(verificationApi, p.project?.id ?? null, p.currentRevision?.number ?? null, p.finishedRuns);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ text: string } | null>(null);
  const [open, setOpen] = useState<{ run: RunView; step: StepView; trigger: HTMLElement } | null>(null);
  const [dismissedBudget, setDismissedBudget] = useState<ReadonlySet<string>>(new Set());
  const [hiddenIds, setHiddenIds] = useState<ReadonlySet<string>>(new Set());
  const [lockIds, setLockIds] = useState<string[] | null>(null);
  const [lockFailed, setLockFailed] = useState(false);
  const [partsOpen, setPartsOpen] = useState(false);
  const [tab, setTab] = useState<TabId>("design");
  const [shownProject, setShownProject] = useState<string | null>(null);
  // A panel (requirements, references, settings) replaces the chat; the chat stays mounted so runs keep streaming.
  const [panel, setPanel] = useState<{ kind: "requirements" | "references" | "settings" | "trace" | "inspector" | "history"; opener: HTMLElement | null; runId?: string; stepId?: string } | null>(null);
  const [overlay, setOverlay] = useState<OverlayPart[] | null>(null); // History compare (the viewport draws it only while that panel is open)
  const [helpRequest, setHelpRequest] = useState(0);
  const [liveConfig, setLiveConfig] = useState<Config | null>(null);
  const settingsButton = useRef<HTMLButtonElement>(null);
  // Latest view of every run the chat shows: Trace and Inspector read their run from here.
  const [runs, setRuns] = useState<Record<string, RunView>>({});
  const { reportRun } = p;
  const onReportRun = useCallback((run: RunView) => {
    reportRun(run);
    // skip identical reports: a feed that rebuilds its view every render would otherwise loop
    setRuns((r) => (r[run.runId]?.lastSeq === run.lastSeq && r[run.runId]?.status === run.status ? r : { ...r, [run.runId]: run }));
  }, [reportRun]);
  if (shownProject !== (p.project?.id ?? null)) {
    // another project is shown: nothing selected, opened or typed belongs to it
    setShownProject(p.project?.id ?? null);
    setSelectedId(null);
    setDraft(null);
    setOpen(null);
    setDismissedBudget(new Set());
    setRuns({});
    setPanel(null);
    setHiddenIds(new Set());
    setLockIds(null);
    setLockFailed(false);
    setPartsOpen(false);
    setTab("design");
  }

  const currentId = p.project?.id ?? null;
  const requirements = useRequirements(reqApi, currentId, p.running);
  const references = useReferences(refApi, currentId);
  const settings = useSettings(setApi);
  const config = liveConfig ?? p.config;
  const refreshConfig = () => void getConfig().then(setLiveConfig, () => undefined);
  const closePanel = () => setPanel(null);
  const lastRunId = p.transcript.filter((i) => i.kind === "run").at(-1)?.runId ?? null;
  // Entry points of Trace and Inspector; the run defaults to the latest one .
  const openRunPanel = (kind: "trace" | "inspector", runId?: string, stepId?: string, opener?: HTMLElement | null) => {
    const id = runId ?? lastRunId;
    if (!id || !runs[id]) return;
    setOpen(null);
    setPanel({ kind, opener: opener ?? (document.activeElement as HTMLElement | null), runId: id, stepId });
  };
  // Seam for the ⋯ menu (add-menu-and-export): runId defaults to the latest run.
  const runViews = { openTrace: (runId?: string) => openRunPanel("trace", runId), openInspector: (runId?: string) => openRunPanel("inspector", runId) };
  const panelRun = panel?.runId ? runs[panel.runId] : undefined;
  const proposedCount = requirements.requirements.filter((r) => r.status === "proposed").length;

  // The `⋯` menu: an entry exists only when its destination does (Trace, Inspector and Compare add theirs with their changes).
  const opener = () => document.activeElement as HTMLElement | null; // the menu returns focus to its button before selecting
  const menuItems: MenuItem[] = p.project
    ? [
        ...(lastRunId && runs[lastRunId]
          ? [
              { id: "trace", label: t("menu.trace"), onSelect: () => runViews.openTrace() },
              { id: "inspector", label: t("menu.inspector"), onSelect: () => runViews.openInspector() },
            ]
          : []),
        ...(p.currentRevision ? [{ id: "compare", label: t("menu.compare"), onSelect: () => setPanel({ kind: "history", opener: opener() }) }] : []),
        { id: "requirements", label: t("menu.requirements"), onSelect: () => setPanel({ kind: "requirements", opener: opener() }) },
        { id: "references", label: t("menu.references"), onSelect: () => setPanel({ kind: "references", opener: opener() }) },
        { id: "parts", label: t("menu.parts"), onSelect: () => setPartsOpen(true) },
        { id: "shortcuts", label: t("menu.shortcuts"), onSelect: () => setHelpRequest((n) => n + 1) },
        {
          id: "settings",
          label: t("menu.settings"),
          onSelect: () => {
            settings.reload();
            setPanel({ kind: "settings", opener: opener() });
          },
        },
      ]
    : [];

  const parts = useMemo(() => p.currentRevision?.parts ?? [], [p.currentRevision]);
  const assembling = tab === "assembly";
  const assembly = useAssemblyView(assemblyApi, p.project?.id ?? null, p.currentRevision?.number ?? null, assembling);
  // Stable identities: a new `parts` array would restart the viewport's cross-fade on every re-render (the slide re-renders per frame).
  const shownParts = useMemo(() => parts.filter((x) => !hiddenIds.has(x.id)), [parts, hiddenIds]);
  const viewportHidden = useMemo(() => (assembling && assembly.scene ? new Set([...hiddenIds, ...assembly.scene.hidden]) : hiddenIds), [assembling, assembly.scene, hiddenIds]);
  const selected = pruneSelection(parts, selectedId); // a part missing from the new revision is deselected
  const selectedPart = parts.find((x) => x.id === selected);

  const toggleLock = async (id: string, locked: boolean) => {
    if (p.project) p.adoptRevision(await actionsApi.lockPart(p.project.id, id, locked));
  };
  const closeParts = useCallback(() => setPartsOpen(false), []);
  const toggleHidden = (id: string) =>
    setHiddenIds((s) => {
      const next = new Set(s);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  const dismissBudget = (runId: string) => setDismissedBudget((s) => new Set(s).add(runId));
  // each run starts without chat history, so a continuation must restate what the user asked for
  const originalRequest = (runId: string) =>
    p.transcript.flatMap((i) => (i.kind === "user" && i.message.run_id === runId ? [i.message.text] : []))[0] ?? "";

  const renderRunStatus = (feed: RunFeed) => (
    <>
      <ReconnectingBanner streamStatus={feed.streamStatus} />
      <ConnectionLostCallout streamStatus={feed.streamStatus} onRetry={feed.retry ?? (() => {})} onStayOffline={feed.stayOffline ?? (() => {})} />
      {feed.run.runId === lastRunId && config?.limits && <BudgetMeter used={toolCallsUsed(feed.run)} limit={config.limits.max_tool_calls} />}
      {feed.run.runId === lastRunId && p.project && config?.autonomy === "ask" && needsApproval(feed.run) && (
        <ApprovalCallout projectId={p.project.id} api={setApi} onContinue={() => void p.send(t("state.approvedPrompt"), selected ?? undefined)} />
      )}
      <AskCard run={feed.run} api={actionsApi} />
      {feed.run.status === "budget_exceeded" && !dismissedBudget.has(feed.run.runId) && (
        <BudgetCallout
          iterations={feed.run.usage?.iterations ?? 0}
          revisionNumber={feed.run.revisions.at(-1)?.number ?? null}
          onStopHere={() => dismissBudget(feed.run.runId)}
          onContinue={() => {
            const request = originalRequest(feed.run.runId);
            dismissBudget(feed.run.runId);
            // "Raise limit" raises the limits in the backend first, then continues in a fresh run
            void raiseLimitThenContinue(setApi, async () => {
              await p.send(t("state.continuePrompt", { request }), selected ?? undefined);
            }).then(refreshConfig);
          }}
        />
      )}
    </>
  );

  return (
    <div className={panel ? "workspace workspace--panel" : "workspace"}>
      <TopBar
        projectName={p.project?.name ?? null}
        revisionNumber={p.currentRevision?.number ?? null}
        verification={verification}
        tab={tab}
        onTab={setTab}
        revisions={p.project ? { api: actionsApi, projectId: p.project.id, onRestored: p.adoptRevision, onOpenHistory: (opener) => setPanel({ kind: "history", opener }) } : undefined}
        projects={p.project ? { id: p.project.id, list: p.listProjects, onOpen: p.open, onNew: p.startNew } : undefined}
        menuItems={menuItems}
        exporter={p.project && p.currentRevision && <ExportButton projectId={p.project.id} projectName={p.project.name} revisionNumber={p.currentRevision.number} verification={verification} />}
        actions={
          p.project && (
            <>
              <RequirementsButton total={requirements.requirements.length} unreviewed={proposedCount} onOpen={(opener) => setPanel({ kind: "requirements", opener })} />
              <ReferencesButton count={references.references.length} onOpen={(opener) => setPanel({ kind: "references", opener })} />
              <SettingsButton
                ref={settingsButton}
                onOpen={() => {
                  settings.reload();
                  setPanel({ kind: "settings", opener: settingsButton.current });
                }}
              />
            </>
          )
        }
      />
      {panel && (
        <div className="workspace__panel">
          {panel.kind === "requirements" && (
            <RequirementsPanel requirements={requirements.requirements} actions={requirements.actions} onBack={closePanel} opener={panel.opener} />
          )}
          {panel.kind === "references" && p.project && (
            <ReferencesPanel
              references={references.references}
              actions={{ addUrl: references.addUrl, upload: references.upload, remove: references.remove }}
              imageUrl={(id) => refApi.imageUrl(p.project!.id, id)}
              onBack={closePanel}
              opener={panel.opener}
              error={references.error}
              busy={references.busy}
            />
          )}
          {panel.kind === "history" && p.project && p.currentRevision && (
            <HistoryPanel api={actionsApi} projectId={p.project.id} currentNumber={p.currentRevision.number} onBack={closePanel} opener={panel.opener} onRestored={p.adoptRevision} onOverlay={setOverlay} onOpenRun={runViews.openTrace} />
          )}
          {panel.kind === "trace" && panelRun && (
            <TraceView run={panelRun} onOpenStep={(run, step, trigger) => setOpen({ run, step, trigger })} onBack={closePanel} opener={panel.opener} />
          )}
          {panel.kind === "inspector" && panelRun && <InspectorView run={panelRun} initialStepId={panel.stepId} onBack={closePanel} opener={panel.opener} />}
          {panel.kind === "settings" &&
            (settings.settings ? (
              <SettingsPanel api={setApi} settings={settings.settings} catalog={settings.catalog} config={config} onBack={closePanel} opener={panel.opener} onChanged={() => { settings.reload(); refreshConfig(); }} />
            ) : (
              <p role="status">{t("settings.loading")}</p>
            ))}
        </div>
      )}
      <Chat
        transcript={p.transcript}
        useRunFeed={useRunFeed}
        onReportRun={onReportRun}
        onViewTrace={runViews.openTrace}
        onOpenStep={(run, step, trigger) => setOpen({ run, step, trigger })}
        renderRunStatus={renderRunStatus}
        onPickExample={p.project ? (text) => setDraft({ text }) : undefined}
        composer={{
          onSend: async (text) => {
            setLockIds(null);
            const sent = await p.send(text, selected ?? undefined);
            const ids = sent ? suggestLocks(selected ? `@${selected} ${text}` : text, parts) : [];
            setLockIds(ids.length > 0 ? ids : null);
            return sent;
          },
          onStop: p.cancel,
          draft,
          placeholder: p.transcript.length === 0 ? t("composer.placeholder.empty") : undefined,
          sending: p.sending || composerDisabled(config),
          running: p.running,
          alert: p.alert,
          chip: selectedPart ? { label: `@${selectedPart.id} ${selectedPart.name}`, onRemove: () => setSelectedId(null) } : null,
        }}
      >
        <NoKeyCallout config={config} />
        <LiveAgentOffNotice config={config} />
        {lockIds && (
          <LockSuggestion
            ids={lockIds}
            onLock={async (ids) => {
              for (const id of ids) await toggleLock(id, true);
              setLockIds(null);
            }}
            onDismiss={() => setLockIds(null)}
          />
        )}
        <RequirementsToast message={requirements.toast} />
      </Chat>
      <main>
        <Viewport
          parts={shownParts}
          alsoHidden={viewportHidden}
          extraOffsetsMm={assembling ? assembly.scene?.offsets : undefined}
          diffOverlay={panel?.kind === "history" ? overlay : null}
          preview={Object.values(runs).flatMap(previewOfRun)}
          projectId={assembling ? undefined : p.project?.id} // boxes only: the GLB cannot hide a part's fasteners or move one part
          revisionNumber={p.currentRevision?.number}
          helpRequest={helpRequest}
          onTogglePartsList={() => setPartsOpen((o) => !o)}
          selectedId={selected}
          onSelect={setSelectedId}
          onClear={() => setSelectedId(null)}
          revisionError={p.alert === t("error.revision")}
          onAsk={() => setDraft({ text: t("selection.askPrefill") })}
          onToggleLock={(id, locked) => {
            setLockFailed(false);
            toggleLock(id, locked).catch(() => setLockFailed(true));
          }}
        />
        <PartsLayer
          open={partsOpen}
          onClose={closeParts}
          parts={parts}
          selectedId={selected}
          hiddenIds={hiddenIds}
          verification={verification}
          onSelect={setSelectedId}
          onToggleHidden={toggleHidden}
          onToggleLock={toggleLock}
        />
        {assembling && <AssemblyDock view={assembly} parts={parts} />}
        {lockFailed && (
          <p role="alert" className="viewport__alert">
            {t("parts.lockError")}
          </p>
        )}
        {open && (
          <StepDrawer
            step={open.step}
            events={open.run.events}
            trigger={open.trigger}
            onClose={() => setOpen(null)}
            runId={open.run.runId}
            decisions={open.run.decisions}
            revisions={open.run.revisions}
            partIds={parts.map((x) => x.id)}
            onShowIn3D={setSelectedId}
            onOpenTrace={(runId, stepId) => openRunPanel("trace", runId, stepId, open.trigger)}
            onOpenInspector={(runId, stepId) => openRunPanel("inspector", runId, stepId, open.trigger)}
          />
        )}
      </main>
    </div>
  );
}
