import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as client from "../api/client";
import { ApiError } from "../api/client";
import type { AgentEvent, Config, Message, Project, Revision, RunStatus, RunView } from "../api/types";
import type { TranscriptItem } from "../components/Chat/types";
import { t } from "../i18n/t";

export type ProjectApi = Pick<
  typeof client,
  "getConfig" | "listProjects" | "createProject" | "getProject" | "getMessages" | "listRuns" | "getRun" | "startRun" | "cancelRun" | "getRevision"
>;
type KeyValueStore = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export const PROJECT_KEY = "timber.projectId";

interface RunEntry {
  runId: string;
  number: number;
  initialEvents: AgentEvent[];
  follow: boolean;
}

interface Data {
  project: Project;
  revision: Revision | null;
  config: Config | null;
  messages: Message[];
  runs: RunEntry[];
  statuses: Record<string, RunStatus>;
}

function describe(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return t("error.runActive");
    return error.status === 0 ? t("error.network") : error.message;
  }
  return t("error.generic");
}

/** Loads one known project completely. With `onlyIfEmpty` a project that has messages answers null. */
async function openProject(api: ProjectApi, id: string, onlyIfEmpty = false): Promise<Data | null> {
  const [{ project, current_revision: revision }, messages] = await Promise.all([api.getProject(id), api.getMessages(id)]);
  if (onlyIfEmpty && messages.length > 0) return null;
  const [summaries, config] = await Promise.all([api.listRuns(id), api.getConfig().catch(() => null)]);
  const details = await Promise.all(summaries.map((s) => api.getRun(s.run_id)));
  return {
    project,
    revision,
    config,
    messages,
    runs: details.map((d, i) => ({ runId: d.run_id, number: i + 1, initialEvents: d.events, follow: d.status === "running" })),
    statuses: Object.fromEntries(details.map((d) => [d.run_id, d.status])),
  };
}

/** A new project has no messages, runs or revision, so nothing but the config is read. */
async function createFresh(api: ProjectApi): Promise<Data> {
  const [project, config] = await Promise.all([api.createProject(t("project.defaultName")), api.getConfig().catch(() => null)]);
  return { project, revision: null, config, messages: [], runs: [], statuses: {} };
}

/** Never shows a previous conversation: reuses the stored project only while it is still empty. */
async function bootstrap(api: ProjectApi, storage: KeyValueStore, openId?: string): Promise<Data> {
  if (openId) return (await openProject(api, openId)) as Data;
  const stored = storage.getItem(PROJECT_KEY);
  if (stored) {
    try {
      const reused = await openProject(api, stored, true);
      if (reused) return reused;
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
      storage.removeItem(PROJECT_KEY);
    }
  }
  return createFresh(api);
}

/** Each stored user message is followed by the card of the run it started; stored assistant messages are ignored. */
function toTranscript(messages: Message[], runs: RunEntry[]): TranscriptItem[] {
  const byRun = new Map(runs.map((r) => [r.runId, r]));
  const shown = new Set<string>();
  const items: TranscriptItem[] = [];
  for (const message of messages) {
    if (message.role !== "user") continue;
    items.push({ kind: "user", message });
    const run = message.run_id ? byRun.get(message.run_id) : undefined;
    if (run) {
      shown.add(run.runId);
      items.push({ kind: "run", ...run });
    }
  }
  for (const run of runs) if (!shown.has(run.runId)) items.push({ kind: "run", ...run }); // never hide a run
  return items;
}

/** `openId` opens that project instead of bootstrapping (tests, and a future router). */
export function useProject(api: ProjectApi = client, storage: KeyValueStore = window.localStorage, openId?: string) {
  const [data, setData] = useState<Data | null>(null);
  const [alert, setAlert] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const boot = useRef<Promise<Data> | null>(null);
  const applied = useRef(false);
  const requestedRevision = useRef(0);
  const dataRef = useRef<Data | null>(null);
  const switches = useRef(0); // counts open/new-project requests; an older answer is discarded
  // layout effect: runs before the passive effects of child run cards that call reportRun in the same commit
  useLayoutEffect(() => {
    dataRef.current = data;
  }, [data]);

  const apply = useCallback(
    (d: Data) => {
      storage.setItem(PROJECT_KEY, d.project.id);
      requestedRevision.current = d.revision?.number ?? 0;
      setAlert(null);
      setSending(false);
      setData(d);
    },
    [storage],
  );

  useEffect(() => {
    let live = true;
    boot.current ??= bootstrap(api, storage, openId); // one bootstrap even under StrictMode's double effect
    boot.current.then(
      (d) => {
        if (!live || applied.current || switches.current !== 0) return; // apply the bootstrap snapshot once, unless the user already switched
        applied.current = true;
        apply(d);
      },
      (error) => live && setAlert(describe(error)),
    );
    return () => {
      live = false;
    };
  }, [api, storage, openId, apply]);

  const change = useCallback(
    async (load: () => Promise<Data>) => {
      const mine = ++switches.current;
      try {
        const d = await load();
        if (mine === switches.current) apply(d);
      } catch (error) {
        if (mine === switches.current) setAlert(describe(error));
      }
    },
    [apply],
  );
  const open = useCallback(
    (id: string) => (id === dataRef.current?.project.id ? Promise.resolve() : change(() => openProject(api, id) as Promise<Data>)),
    [api, change],
  );
  const startNew = useCallback(() => change(() => createFresh(api)), [api, change]);
  const listProjects = useCallback(() => api.listProjects(), [api]);

  const send = useCallback(
    async (text: string, contextPartId?: string | null): Promise<boolean> => {
      const current = dataRef.current;
      if (!current) return false;
      const body = contextPartId ? `@${contextPartId} ${text}` : text;
      setSending(true);
      setAlert(null);
      try {
        const { run_id } = await api.startRun(current.project.id, body);
        setData((d) =>
          d && d.project.id === current.project.id // the user may have switched projects while startRun was in flight
            ? {
                ...d,
                messages: [...d.messages, { id: `local-${run_id}`, project_id: d.project.id, role: "user", text: body, run_id, created_at: new Date().toISOString() }],
                runs: [...d.runs, { runId: run_id, number: d.runs.length + 1, initialEvents: [], follow: true }],
                statuses: { ...d.statuses, [run_id]: "running" },
              }
            : d,
        );
        return true;
      } catch (error) {
        setAlert(describe(error));
        return false;
      } finally {
        setSending(false);
      }
    },
    [api],
  );

  const activeRunId = useMemo(() => {
    const running = data?.runs.filter((r) => data.statuses[r.runId] === "running") ?? [];
    return running.at(-1)?.runId ?? null;
  }, [data]);

  const cancel = useCallback(async () => {
    if (activeRunId) await api.cancelRun(activeRunId).catch((error: unknown) => setAlert(describe(error)));
  }, [api, activeRunId]);

  // Called by the chat whenever a run's live view changes: tracks the active-run lock and the newest revision.
  const reportRun = useCallback(
    (run: RunView) => {
      setData((d) => (d && d.statuses[run.runId] !== run.status ? { ...d, statuses: { ...d.statuses, [run.runId]: run.status } } : d));
      const newest = Math.max(0, ...run.revisions.map((r) => r.number));
      const project = dataRef.current?.project;
      if (project && newest > requestedRevision.current) {
        requestedRevision.current = newest;
        api.getRevision(project.id, newest).then(
          (revision) => setData((d) => (d && d.project.id === project.id ? { ...d, revision } : d)), // swap only after the fetch succeeded, and only for the project still shown
          () => dataRef.current?.project.id === project.id && setAlert(t("error.revision")),
        );
      }
    },
    [api],
  );

  /** Makes `revision` the current one (restore, lock); later run reports only refetch newer revisions. */
  const adoptRevision = useCallback((revision: Revision) => {
    requestedRevision.current = Math.max(requestedRevision.current, revision.number);
    setData((d) => (d ? { ...d, revision } : d));
  }, []);

  return {
    project: data?.project ?? null,
    currentRevision: data?.revision ?? null,
    config: data?.config ?? null,
    transcript: useMemo(() => (data ? toTranscript(data.messages, data.runs) : []), [data]),
    alert,
    sending,
    running: activeRunId !== null,
    finishedRuns: data ? Object.values(data.statuses).filter((s) => s !== "running").length : 0,
    send,
    cancel,
    reportRun,
    adoptRevision,
    open,
    startNew,
    listProjects,
  };
}
