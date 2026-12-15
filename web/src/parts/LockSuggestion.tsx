import { useState } from "react";
import { t } from "../i18n/t";
import "./parts.css";

/** "Lock P-010, P-011? [Lock] [No]" under the composer (Flow C). */
export function LockSuggestion({ ids, onLock, onDismiss }: { ids: string[]; onLock: (ids: string[]) => Promise<void>; onDismiss: () => void }) {
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const lock = async () => {
    setBusy(true);
    setFailed(false);
    try {
      await onLock(ids);
    } catch {
      setFailed(true);
      setBusy(false);
    }
  };
  return (
    <section className="lock-suggestion" aria-label={t("lockSuggestion.label")}>
      <span>{t("lockSuggestion.text", { ids: ids.join(", ") })}</span>
      <button type="button" disabled={busy} onClick={() => void lock()}>
        {t("lockSuggestion.lock")}
      </button>
      <button type="button" disabled={busy} onClick={onDismiss}>
        {t("lockSuggestion.no")}
      </button>
      {failed && (
        <p role="alert" className="lock-suggestion__alert">
          {t("parts.lockError")}
        </p>
      )}
    </section>
  );
}
