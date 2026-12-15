import { useState } from "react";
import type { RunView, StepView } from "./api/types";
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
import { answerQuestion, getRevisionDiff, getRevisionVerification, getVerification, listRevisions, lockPart, restoreRevision } from "./api/client";
import { AskCard, type AskApi } from "./ask/AskCard";
import { LockSuggestion } from "./parts/LockSuggestion";
import { PartsLayer } from "./parts/PartsLayer";
import { suggestLocks } from "./parts/suggestLocks";
import type { RevisionsApi } from "./revisions/RevisionPopover";
import { useVerification, type VerificationApi } from "./verification/useVerification";
import { Viewport } from "./viewport/Viewport";
import { pruneSelection } from "./viewport/pruneSelection";
import "./App.css";

/** Live feed of one run: folds the stored events, then follows the SSE stream when the run is still running. */
const useStreamFeed: UseRunFeed = ({ runId, initialEvents, follow }) => {
  const [initial] = useState(() => foldEvents(runId, initialEvents));
  const stream = useRunStream(follow ? runId : null, initial);
  return { run: stream.run ?? initial, streamStatus: stream.streamStatus, retry: stream.retryNow, stayOffline: stream.stayOffline };
};

const realVerification: VerificationApi = { getVerification };

/** Revision history, part locks and question answers (add-revision-popover, add-part-lock, add-furniture-tools). */
export type ActionsApi = RevisionsApi & AskApi & { lockPart: typeof lockPart };
const realActions: ActionsApi = { listRevisions, restoreRevision, getRevisionDiff, getRevisionVerification, lockPart, answerQuestion };

interface AppProps {
  api?: ProjectApi;
  storage?: Pick<Storage, "getItem" | "setItem" | "removeItem">;
  /** Opens this project instead of starting a clean one (tests; a future router). */
  projectId?: string;
  useRunFeed?: UseRunFeed;
  verificationApi?: VerificationApi;
  actionsApi?: ActionsApi;
}

export default function App({ api, storage, projectId, useRunFeed = useStreamFeed, verificationApi = realVerification, actionsApi = realActions }: AppProps) {
  const p = useProject(api, storage, projectId);
  const verification = useVerification(verificationApi, p.project?.id ?? null, p.currentRevision?.number ?? null, p.finishedRuns);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ text: string } | null>(null);
  const [open, setOpen] = useState<{ run: RunView; step: StepView; trigger: HTMLElement } | null>(null);
  const [dismissedBudget, setDismissedBudget] = useState<ReadonlySet<string>>(new Set());
  const [hiddenIds, setHiddenIds] = useState<ReadonlySet<string>>(new Set());
  const [lockIds, setLockIds] = useState<string[] | null>(null);
  const [lockFailed, setLockFailed] = useState(false);
  const [shownProject, setShownProject] = useState<string | null>(null);
  if (shownProject !== (p.project?.id ?? null)) {
    // another project is shown: nothing selected, opened or typed belongs to it
    setShownProject(p.project?.id ?? null);
    setSelectedId(null);
    setDraft(null);
    setOpen(null);
    setDismissedBudget(new Set());
    setHiddenIds(new Set());
    setLockIds(null);
    setLockFailed(false);
  }

  const parts = p.currentRevision?.parts ?? [];
  const selected = pruneSelection(parts, selectedId); // a part missing from the new revision is deselected
  const selectedPart = parts.find((x) => x.id === selected);

  const toggleLock = async (id: string, locked: boolean) => {
    if (p.project) p.adoptRevision(await actionsApi.lockPart(p.project.id, id, locked));
  };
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
      <AskCard run={feed.run} api={actionsApi} />
      {feed.run.status === "budget_exceeded" && !dismissedBudget.has(feed.run.runId) && (
        <BudgetCallout
          iterations={feed.run.usage?.iterations ?? 0}
          revisionNumber={feed.run.revisions.at(-1)?.number ?? null}
          onStopHere={() => dismissBudget(feed.run.runId)}
          onContinue={() => {
            const request = originalRequest(feed.run.runId);
            dismissBudget(feed.run.runId);
            void p.send(t("state.continuePrompt", { request }), selected ?? undefined);
          }}
        />
      )}
    </>
  );

  return (
    <div className="workspace">
      <TopBar
        projectName={p.project?.name ?? null}
        revisionNumber={p.currentRevision?.number ?? null}
        verification={verification}
        revisions={p.project ? { api: actionsApi, projectId: p.project.id, onRestored: p.adoptRevision } : undefined}
        projects={p.project ? { id: p.project.id, list: p.listProjects, onOpen: p.open, onNew: p.startNew } : undefined}
      />
      <Chat
        transcript={p.transcript}
        useRunFeed={useRunFeed}
        onReportRun={p.reportRun}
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
          sending: p.sending || composerDisabled(p.config),
          running: p.running,
          alert: p.alert,
          chip: selectedPart ? { label: `@${selectedPart.id} ${selectedPart.name}`, onRemove: () => setSelectedId(null) } : null,
        }}
      >
        <NoKeyCallout config={p.config} />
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
      </Chat>
      <main>
        <Viewport
          parts={parts.filter((x) => !hiddenIds.has(x.id))}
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
          parts={parts}
          selectedId={selected}
          hiddenIds={hiddenIds}
          verification={verification}
          onSelect={setSelectedId}
          onToggleHidden={toggleHidden}
          onToggleLock={toggleLock}
        />
        {lockFailed && (
          <p role="alert" className="viewport__alert">
            {t("parts.lockError")}
          </p>
        )}
        {open && <StepDrawer step={open.step} events={open.run.events} trigger={open.trigger} onClose={() => setOpen(null)} />}
      </main>
    </div>
  );
}
