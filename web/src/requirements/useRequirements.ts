import { useCallback, useEffect, useRef, useState } from "react";
import { t } from "../i18n/t";
import type { RequirementsApi } from "./api";
import type { Requirement } from "./types";

const same = (a: Requirement, b: Requirement) => a.text === b.text && a.priority === b.priority;

/** Preserved = unchanged since the run started; updated = edited, added or removed during the run. */
function summary(before: Requirement[], after: Requirement[]): string | null {
  if (before.length === 0 && after.length === 0) return null;
  const old = new Map(before.map((r) => [r.id, r]));
  const preserved = after.filter((r) => old.has(r.id) && same(old.get(r.id)!, r)).length;
  const changed = after.length - preserved + before.filter((r) => !after.some((a) => a.id === r.id)).length;
  const head = t(preserved === 1 ? "req.toast.preserved.one" : "req.toast.preserved.other", { n: preserved });
  return changed > 0 ? `${head} · ${t("req.toast.updated", { m: changed })}` : head;
}

export function useRequirements(api: RequirementsApi, projectId: string | null, running: boolean) {
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [toast, setToast] = useState<{ projectId: string | null; message: string | null }>({ projectId, message: null });
  const latest = useRef<Requirement[]>([]);
  const snapshot = useRef<Requirement[]>([]);
  const wasRunning = useRef(running);
  const requests = useRef(0);

  const apply = useCallback((rows: Requirement[]) => {
    latest.current = rows;
    setRequirements(rows);
  }, []);

  /** Fetches the list; the newest request wins, so a slow answer for a previous project is dropped. */
  const fetchList = useCallback(async (): Promise<Requirement[] | null> => {
    const mine = ++requests.current;
    if (!projectId) return null;
    try {
      const rows = await api.list(projectId);
      return mine === requests.current ? rows : null;
    } catch {
      return null; // keep what is shown; the panel still works on the last known list
    }
  }, [api, projectId]);

  const load = useCallback(() => fetchList().then((rows) => (rows && apply(rows), rows)), [fetchList, apply]);

  useEffect(() => {
    void fetchList().then((rows) => rows && apply(rows));
  }, [fetchList, apply]);

  useEffect(() => {
    if (running && !wasRunning.current) snapshot.current = latest.current;
    if (!running && wasRunning.current) {
      void fetchList().then((rows) => {
        if (!rows) return;
        apply(rows);
        setToast({ projectId, message: summary(snapshot.current, rows) });
      });
    }
    wasRunning.current = running;
  }, [running, fetchList, apply, projectId]);

  const act = (call: (id: string) => Promise<unknown>) => async (id: string) => {
    try {
      await call(id);
    } finally {
      await load(); // the server decides: always show its list afterwards
    }
  };

  return {
    requirements: projectId ? requirements : [],
    actions: {
      confirm: act((id) => api.confirm(projectId!, id)),
      remove: act((id) => api.remove(projectId!, id)),
      edit: async (id: string, text: string) => act((i) => api.patch(projectId!, i, { text }))(id),
    },
    toast: toast.projectId === projectId ? toast.message : null, // a toast never follows you into another project
    dismissToast: () => setToast({ projectId, message: null }),
    reload: () => void load(),
  };
}
