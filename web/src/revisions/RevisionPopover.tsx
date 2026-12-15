import { useCallback, useEffect, useId, useRef, useState } from "react";
import type * as client from "../api/client";
import { ApiError } from "../api/client";
import type { RevisionDiff, RevisionSummary, RevisionVerification, VerificationAnswer, Revision } from "../api/types";
import { t } from "../i18n/t";
import { CheckStatusBadge, VerdictPill } from "../verification/VerdictPill";
import "./revisions.css";

export type RevisionsApi = Pick<typeof client, "listRevisions" | "restoreRevision" | "getRevisionDiff" | "getRevisionVerification">;

const pad = (n: number) => String(n).padStart(2, "0");
const message = (error: unknown, fallback: string) => (error instanceof ApiError && error.status !== 0 ? error.message : fallback);

type Load<T> = { state: "loading" } | { state: "error" } | { state: "ready"; value: T };
type Compared = Load<{ diff: RevisionDiff; verification: RevisionVerification }>;

function DiffSummary({ diff, verification }: { diff: RevisionDiff; verification: RevisionVerification }) {
  const groups = [
    { key: "added", ids: diff.added },
    { key: "removed", ids: diff.removed },
    { key: "modified", ids: diff.modified.map((m) => m.part_id) },
  ] as const;
  const report = verification.report;
  return (
    <div className="revpop__compare">
      <ul className="revpop__diff">
        {groups.map(({ key, ids }) => (
          <li key={key}>
            <strong>{t(`revisions.diff.${key}`, { n: ids.length })}</strong>
            {ids.length > 0 && <span className="revpop__ids"> {ids.join(", ")}</span>}
          </li>
        ))}
      </ul>
      {groups.every((g) => g.ids.length === 0) && <p className="revpop__muted">{t("revisions.diff.same")}</p>}
      <VerdictPill verdict={report === null ? "none" : report.verdict} />
    </div>
  );
}

/** Non-modal popover under the revision button: checks of the current report, revision list with Compare / Restore. */
export function RevisionPopover({
  api,
  projectId,
  currentNumber,
  verification,
  onClose,
  onRestored,
  onOpenHistory,
}: {
  api: RevisionsApi;
  projectId: string;
  currentNumber: number;
  verification: VerificationAnswer | null | undefined;
  /** `refocus`: give focus back to the button (Escape, a finished restore). */
  onClose: (refocus: boolean) => void;
  onRestored: (revision: Revision, from: number) => void;
  onOpenHistory?: () => void;
}) {
  const titleId = useId();
  const root = useRef<HTMLDivElement>(null);
  const [revisions, setRevisions] = useState<Load<RevisionSummary[]>>({ state: "loading" });
  const [compared, setCompared] = useState<Record<number, Compared>>({});
  const [expanded, setExpanded] = useState<ReadonlySet<number>>(new Set());
  const [restoring, setRestoring] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);
  const report = verification?.report ?? null;

  const fetchList = useCallback(
    () =>
      api.listRevisions(projectId).then(
        (value) => setRevisions({ state: "ready", value }),
        () => setRevisions({ state: "error" }),
      ),
    [api, projectId],
  );
  useEffect(() => void fetchList(), [fetchList]);
  const retry = () => {
    setRevisions({ state: "loading" });
    void fetchList();
  };

  useEffect(() => root.current?.focus(), []);

  useEffect(() => {
    // Capture phase on the document: the popover wins over the viewport's own Escape handler (WEB-FRONTEND-062).
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onClose(true);
    };
    const onPress = (e: PointerEvent) => {
      const target = e.target as Node;
      if (!root.current?.contains(target) && !(target as Element).closest?.(".revbtn")) onClose(false);
    };
    const trapTab = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return;
      const items = [...(root.current?.querySelectorAll<HTMLElement>("button:not([disabled]), a[href]") ?? [])];
      if (items.length === 0) return e.preventDefault();
      const [first, last] = [items[0]!, items.at(-1)!];
      const active = document.activeElement;
      if (e.shiftKey && (active === first || active === root.current)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    };
    const dialog = root.current;
    dialog?.addEventListener("keydown", trapTab);
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("pointerdown", onPress, true);
    return () => {
      dialog?.removeEventListener("keydown", trapTab);
      document.removeEventListener("keydown", onKey, true);
      document.removeEventListener("pointerdown", onPress, true);
    };
  }, [onClose]);

  const restore = async (number: number) => {
    setRestoring(true);
    setAlert(null);
    try {
      onRestored(await api.restoreRevision(projectId, number), number);
    } catch (error) {
      setAlert(message(error, t("revisions.restoreError")));
      setRestoring(false);
    }
  };

  const toggleCompare = (number: number) => {
    const open = expanded.has(number);
    setExpanded((s) => {
      const next = new Set(s);
      if (open) next.delete(number);
      else next.add(number);
      return next;
    });
    if (open || compared[number]?.state === "ready") return;
    setCompared((c) => ({ ...c, [number]: { state: "loading" } }));
    Promise.all([api.getRevisionDiff(projectId, number, currentNumber), api.getRevisionVerification(projectId, number)]).then(
      ([diff, v]) => setCompared((c) => ({ ...c, [number]: { state: "ready", value: { diff, verification: v } } })),
      () => setCompared((c) => ({ ...c, [number]: { state: "error" } })),
    );
  };

  return (
    <div role="dialog" aria-labelledby={titleId} tabIndex={-1} ref={root} className="revpop">
      <h2 id={titleId} className="revpop__title">
        {t("revisions.title")}
      </h2>
      <section>
        <h3>{t("revisions.checksTitle")}</h3>
        {report === null ? (
          <p className="revpop__muted">{t("revisions.noReport")}</p>
        ) : (
          <ol className="checks" aria-label={t("revisions.checksTitle")}>
            {report.checks.map((c) => (
              <li key={c.check_id} className="check">
                <div className="check__head">
                  <code className="check__id">{c.check_id}</code>
                  <CheckStatusBadge status={c.status} />
                  {c.required && <span className="check__required">{t("check.required")}</span>}
                </div>
                <p className="check__message">{c.message}</p>
                {c.part_ids.length > 0 && <span className="check__parts">{c.part_ids.join(", ")}</span>}
              </li>
            ))}
          </ol>
        )}
      </section>
      <section>
        <h3>{t("revisions.listTitle")}</h3>
        {revisions.state === "loading" && <p className="revpop__muted">{t("revisions.loading")}</p>}
        {revisions.state === "error" && (
          <p>
            {t("revisions.error")}{" "}
            <button type="button" className="revpop__btn" onClick={retry}>
              {t("revisions.retry")}
            </button>
          </p>
        )}
        {revisions.state === "ready" && (
          <ol className="revpop__list" aria-label={t("revisions.listTitle")}>
            {[...revisions.value].reverse().map((r) => {
              const isCurrent = r.number === currentNumber;
              const detail = compared[r.number];
              return (
                <li key={r.id} className="revpop__row">
                  <div className="revpop__head">
                    <span className="revpop__num">{t("topbar.revision", { n: pad(r.number) })}</span>
                    <span className="revpop__summary">{r.summary}</span>
                    <span className="revpop__muted">{t("revisions.parts", { n: r.parts_count })}</span>
                  </div>
                  {isCurrent ? (
                    <span className="revpop__muted">{t("revisions.current")}</span>
                  ) : (
                    <div className="revpop__actions">
                      <button
                        type="button"
                        className="revpop__btn"
                        aria-label={t("revisions.compareLabel", { n: pad(r.number) })}
                        aria-expanded={expanded.has(r.number)}
                        onClick={() => toggleCompare(r.number)}
                      >
                        {t("revisions.compare")}
                      </button>
                      <button type="button" className="revpop__btn" aria-label={t("revisions.restoreLabel", { n: pad(r.number) })} disabled={restoring} onClick={() => void restore(r.number)}>
                        {t("revisions.restore")}
                      </button>
                    </div>
                  )}
                  {expanded.has(r.number) && detail?.state === "loading" && <p className="revpop__muted">{t("revisions.compare.loading")}</p>}
                  {expanded.has(r.number) && detail?.state === "error" && <p className="revpop__muted">{t("revisions.compare.error")}</p>}
                  {expanded.has(r.number) && detail?.state === "ready" && <DiffSummary {...detail.value} />}
                </li>
              );
            })}
          </ol>
        )}
      </section>
      {alert && (
        <p role="alert" className="revpop__alert">
          {alert}
        </p>
      )}
      {onOpenHistory && (
        <button type="button" className="revpop__link" onClick={onOpenHistory}>
          {t("revisions.history")}
        </button>
      )}
    </div>
  );
}
