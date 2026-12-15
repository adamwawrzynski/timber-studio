import { useRef, useState } from "react";
import type { Config, RunView, StepView } from "./api/types";
import { BudgetCallout } from "./components/Chat/states/BudgetCallout";
import { ConnectionLostCallout } from "./components/Chat/states/ConnectionLostCallout";
import { NoKeyCallout } from "./components/Chat/states/NoKeyCallout";
import { ReconnectingBanner } from "./components/Chat/states/ReconnectingBanner";
import { composerDisabled } from "./components/Chat/states/config";
import { Chat } from "./components/Chat/Chat";
import type { RunFeed, UseRunFeed } from "./components/Chat/types";
import { StepDrawer } from "./components/StepDrawer";
import { TopBar } from "./components/TopBar";
import { t } from "./i18n/t";
import { foldEvents } from "./state/runReducer";
import { type ProjectApi, useProject } from "./state/useProject";
import { useRunStream } from "./state/useRunStream";
import { getConfig, getVerification } from "./api/client";
import { useVerification, type VerificationApi } from "./verification/useVerification";
import { Viewport } from "./viewport/Viewport";
import { pruneSelection } from "./viewport/pruneSelection";
import { ReferencesButton } from "./references/ReferencesButton";
import { ReferencesPanel } from "./references/ReferencesPanel";
import { type ReferencesApi, referencesApi } from "./references/api";
import { useReferences } from "./references/useReferences";
import { RequirementChips } from "./requirements/RequirementChips";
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
}

export default function App({ api, storage, projectId, useRunFeed = useStreamFeed, verificationApi = realVerification, requirementsApi: reqApi = requirementsApi, referencesApi: refApi = referencesApi, settingsApi: setApi = settingsApi }: AppProps) {
  const p = useProject(api, storage, projectId);
  const verification = useVerification(verificationApi, p.project?.id ?? null, p.currentRevision?.number ?? null, p.finishedRuns);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ text: string } | null>(null);
  const [open, setOpen] = useState<{ run: RunView; step: StepView; trigger: HTMLElement } | null>(null);
  const [dismissedBudget, setDismissedBudget] = useState<ReadonlySet<string>>(new Set());
  const [shownProject, setShownProject] = useState<string | null>(null);
  // A panel (requirements, references, settings) replaces the chat; the chat stays mounted so runs keep streaming.
  const [panel, setPanel] = useState<{ kind: "requirements" | "references" | "settings"; opener: HTMLElement | null } | null>(null);
  const [liveConfig, setLiveConfig] = useState<Config | null>(null);
  const settingsButton = useRef<HTMLButtonElement>(null);
  if (shownProject !== (p.project?.id ?? null)) {
    // another project is shown: nothing selected, opened or typed belongs to it
    setShownProject(p.project?.id ?? null);
    setSelectedId(null);
    setDraft(null);
    setOpen(null);
    setDismissedBudget(new Set());
    setPanel(null);
  }

  const currentId = p.project?.id ?? null;
  const requirements = useRequirements(reqApi, currentId, p.running);
  const references = useReferences(refApi, currentId);
  const settings = useSettings(setApi);
  const config = liveConfig ?? p.config;
  const refreshConfig = () => void getConfig().then(setLiveConfig, () => undefined);
  const closePanel = () => setPanel(null);
  const lastRunId = p.transcript.filter((i) => i.kind === "run").at(-1)?.runId ?? null;
  const proposedCount = requirements.requirements.filter((r) => r.status === "proposed").length;

  const parts = p.currentRevision?.parts ?? [];
  const selected = pruneSelection(parts, selectedId); // a part missing from the new revision is deselected
  const selectedPart = parts.find((x) => x.id === selected);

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
        projects={p.project ? { id: p.project.id, list: p.listProjects, onOpen: p.open, onNew: p.startNew } : undefined}
        actions={
          p.project && (
            <>
              <RequirementsButton count={proposedCount} onOpen={(opener) => setPanel({ kind: "requirements", opener })} />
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
        onReportRun={p.reportRun}
        onOpenStep={(run, step, trigger) => setOpen({ run, step, trigger })}
        renderRunStatus={renderRunStatus}
        onPickExample={p.project ? (text) => setDraft({ text }) : undefined}
        composer={{
          onSend: (text) => p.send(text, selected ?? undefined),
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
        {p.transcript.length > 0 && <RequirementChips requirements={requirements.requirements} onOpen={(opener) => setPanel({ kind: "requirements", opener })} />}
        <RequirementsToast message={requirements.toast} />
      </Chat>
      <main>
        <Viewport
          parts={parts}
          projectId={p.project?.id}
          revisionNumber={p.currentRevision?.number}
          selectedId={selected}
          onSelect={setSelectedId}
          onClear={() => setSelectedId(null)}
          revisionError={p.alert === t("error.revision")}
          onAsk={() => setDraft({ text: t("selection.askPrefill") })}
        />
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
          />
        )}
      </main>
    </div>
  );
}
