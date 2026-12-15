import { ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type * as client from "../api/client";
import { ApiError } from "../api/client";
import type { Part, Revision, RevisionDiff, RevisionSummary, RevisionVerification } from "../api/types";
import { t } from "../i18n/t";
import type { RevisionsApi } from "../revisions/RevisionPopover";
import { VerdictPill } from "../verification/VerdictPill";
import { diffOverlay, type OverlayPart } from "./overlay";
import { WhatChanged } from "./WhatChanged";
import "./history.css";

/** Revision list, diff, per-revision reports and restore, plus the parts of a revision for the 3D overlay. */
export type HistoryApi = RevisionsApi & Pick<typeof client, "getRevision">;

const pad = (n: number) => String(n).padStart(2, "0");

const message = (error: unknown, fallback: string) => (error instanceof ApiError && error.status !== 0 ? error.message : fallback);

type Load<T> = { state: "loading" } | { state: "error" } | { state: "ready"; value: T };
type Compared = { diff: RevisionDiff; /** null when a revision's parts could not be fetched: the card still shows, the overlay does not. */ parts: { a: Part[]; b: Part[] } | null };

export interface HistoryPanelProps {
  api: HistoryApi;
  projectId: string;
  currentNumber: number;
  onBack: () => void;
  /** The control that opened the panel; it gets focus back. */
  opener?: HTMLElement | null;
  /** Opens the trace of a run; the run link is shown only when this is given. */
  onOpenRun?: (runId: string) => void;
  /** The restored revision becomes the current one (as in the popover); the panel itself stays open. */
  onRestored: (revision: Revision) => void;
  /** The A-to-B overlay for the viewport; null while there is no diff to draw. */
  onOverlay: (overlay: OverlayPart[] | null) => void;
}

export function HistoryPanel({ api, projectId, currentNumber, onBack, opener, onOpenRun, onRestored, onOverlay }: HistoryPanelProps) {
  const [revisions, setRevisions] = useState<Load<RevisionSummary[]>>({ state: "loading" });
  const [pick, setPick] = useState<{ a: number | null; b: number | null }>({ a: null, b: null });
  const [compared, setCompared] = useState<{ key: string; result: Load<Compared> } | null>(null);
  const [verdicts, setVerdicts] = useState<Record<number, Load<RevisionVerification>>>({});
  const [restoring, setRestoring] = useState(false);
  const [restoreAlert, setRestoreAlert] = useState<string | null>(null);
  const [restoredText, setRestoredText] = useState("");
  const requested = useRef(new Set<number>());

  const fetchList = useCallback(
    () =>
      api.listRevisions(projectId).then(
        (value) => setRevisions({ state: "ready", value }),
        () => setRevisions({ state: "error" }),
      ),
    [api, projectId],
  );
  useEffect(() => void fetchList(), [fetchList]);

  // A verdict is loaded once per revision; a failed load marks that row only.
  const loaded = revisions.state === "ready" ? revisions.value : null;
  useEffect(() => {
    for (const { number } of loaded ?? []) {
      if (requested.current.has(number)) continue;
      requested.current.add(number);
      api.getRevisionVerification(projectId, number).then(
        (value) => setVerdicts((v) => ({ ...v, [number]: { state: "ready", value } })),
        () => setVerdicts((v) => ({ ...v, [number]: { state: "error" } })),
      );
    }
  }, [api, projectId, loaded]);

  const restore = async (number: number) => {
    setRestoring(true);
    setRestoreAlert(null);
    try {
      const revision = await api.restoreRevision(projectId, number);
      onRestored(revision);
      setRestoredText(t("revisions.restored", { from: pad(number), to: pad(revision.number) }));
      void fetchList();
    } catch (error) {
      setRestoreAlert(message(error, t("revisions.restoreError")));
    }
    setRestoring(false);
  };

  // Defaults: B is the current revision, A the one before it. Both follow the current revision until picked.
  const b = pick.b ?? currentNumber;
  const previous = Math.max(0, ...(loaded ?? []).map((r) => r.number).filter((n) => n < currentNumber));
  const a = pick.a ?? (previous || b);
  const same = a === b;
  const key = `${a}-${b}`;
  useEffect(() => {
    if (!loaded || a === b) return;
    let stale = false;
    const done = (result: Load<Compared>) => !stale && setCompared({ key: `${a}-${b}`, result });
    Promise.all([api.getRevisionDiff(projectId, a, b), Promise.all([api.getRevision(projectId, a), api.getRevision(projectId, b)]).catch(() => null)]).then(
      ([diff, revs]) => done({ state: "ready", value: { diff, parts: revs && { a: revs[0].parts, b: revs[1].parts } } }),
      () => done({ state: "error" }),
    );
    return () => {
      stale = true;
    };
  }, [api, projectId, loaded !== null, a, b]); // eslint-disable-line react-hooks/exhaustive-deps -- the list only gates the defaults
  const result: Load<Compared> = compared?.key === key ? compared.result : { state: "loading" };

  const value = !same && result.state === "ready" ? result.value : null;
  const overlay = useMemo(() => (value?.parts ? diffOverlay(value.parts.a, value.parts.b, value.diff) : null), [value]);
  useEffect(() => {
    onOverlay(overlay);
    return () => onOverlay(null);
  }, [overlay, onOverlay]);

  return (
    <section className="history" aria-labelledby="history-title">
      <header className="history__header">
        <button
          type="button"
          className="history__btn"
          onClick={() => {
            onBack();
            opener?.focus();
          }}
        >
          <ArrowLeft aria-hidden="true" size={16} />
          {t("history.back")}
        </button>
        <h2 id="history-title" className="history__title">
          {t("history.title")}
        </h2>
      </header>
      <p role="status" aria-label={t("history.restoreResult")} className="history__muted">
        {restoredText}
      </p>
      {restoreAlert && <p role="alert">{restoreAlert}</p>}
      {revisions.state === "loading" && <p className="history__muted">{t("revisions.loading")}</p>}
      {revisions.state === "error" && (
        <p>
          {t("revisions.error")}{" "}
          <button type="button" className="history__btn" onClick={() => { setRevisions({ state: "loading" }); void fetchList(); }}>
            {t("revisions.retry")}
          </button>
        </p>
      )}
      {loaded && (
        <ol className="history__list" aria-label={t("revisions.listTitle")}>
          {[...loaded].reverse().map((r) => {
            const v = verdicts[r.number];
            return (
              <li key={r.id} className="history__row">
                <div className="history__head">
                  <span className="history__num">{t("topbar.revision", { n: pad(r.number) })}</span>
                  <span className="history__summary">{r.summary}</span>
                </div>
                <div className="history__meta">
                  {(["a", "b"] as const).map((side) => (
                    <button
                      key={side}
                      type="button"
                      className="history__btn"
                      aria-pressed={(side === "a" ? a : b) === r.number}
                      aria-label={t(side === "a" ? "history.setALabel" : "history.setBLabel", { n: pad(r.number) })}
                      onClick={() => setPick((p) => ({ ...p, [side]: r.number }))}
                    >
                      {t(side === "a" ? "history.setA" : "history.setB")}
                    </button>
                  ))}
                  {v?.state === "ready" && <VerdictPill verdict={v.value.report === null ? "none" : v.value.report.verdict} />}
                  {v?.state === "error" && <span className="history__muted">{t("history.verdictError")}</span>}
                  {r.number !== currentNumber && (
                    <button type="button" className="history__btn" aria-label={t("revisions.restoreLabel", { n: pad(r.number) })} disabled={restoring} onClick={() => void restore(r.number)}>
                      {t("revisions.restore")}
                    </button>
                  )}
                  {r.run_id && onOpenRun && (
                    <button type="button" className="history__btn" aria-label={t("history.openTraceLabel", { n: pad(r.number) })} onClick={() => onOpenRun(r.run_id!)}>
                      {t("history.openTrace")}
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      )}
      {loaded && same && <p className="history__muted">{t("history.nothingToCompare")}</p>}
      {loaded && !same && result.state === "loading" && <p className="history__muted">{t("revisions.compare.loading")}</p>}
      {loaded && !same && result.state === "error" && <p className="history__muted">{t("revisions.compare.error")}</p>}
      {loaded && !same && result.state === "ready" && (
        <WhatChanged diff={result.value.diff} verification={verdicts[b]?.state === "ready" ? verdicts[b].value : null} />
      )}
    </section>
  );
}
