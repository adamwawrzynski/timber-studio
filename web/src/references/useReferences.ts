import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { t } from "../i18n/t";
import type { ReferencesApi } from "./api";
import type { Reference, UseFor } from "./types";

const message = (e: unknown) => (e instanceof ApiError ? e.message : t("references.error"));

export function useReferences(api: ReferencesApi, projectId: string | null) {
  // tagged with the project it belongs to, so another project never shows these rows
  const [loaded, setLoaded] = useState<{ projectId: string; rows: Reference[] } | null>(null);
  const [failure, setFailure] = useState<{ projectId: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const reload = useCallback(() => {
    if (!projectId) return;
    const mine = ++latest.current;
    api.list(projectId).then(
      (rows) => mine === latest.current && setLoaded({ projectId, rows }),
      (e: unknown) => mine === latest.current && setFailure({ projectId, text: message(e) }),
    );
  }, [api, projectId]);

  useEffect(reload, [reload]);

  const act = async (work: (id: string) => Promise<unknown>) => {
    if (!projectId) return;
    setBusy(true);
    setFailure(null);
    try {
      await work(projectId);
      reload();
    } catch (e) {
      setFailure({ projectId, text: message(e) });
    } finally {
      setBusy(false);
    }
  };

  return {
    references: loaded?.projectId === projectId ? loaded.rows : [],
    error: failure?.projectId === projectId ? failure.text : null,
    busy,
    reload,
    addUrl: (url: string, useFor: UseFor) => act((id) => api.addUrl(id, url, useFor)),
    upload: (file: File, useFor: UseFor) => act((id) => api.uploadImage(id, file, useFor)),
    remove: (refId: string) => act((id) => api.remove(id, refId)),
  };
}
