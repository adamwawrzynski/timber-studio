import { Gauge } from "lucide-react";
import { t } from "../../../i18n/t";
import "./states.css";

interface Props {
  iterations: number;
  /** Latest revision number, or null when the run produced none. */
  revisionNumber: number | null;
  onStopHere: () => void;
  /** Starts a new run (fresh budget) that picks the task up where it stopped. */
  onContinue: () => void;
}

export function BudgetCallout({ iterations, revisionNumber, onStopHere, onContinue }: Props) {
  const body =
    revisionNumber === null
      ? t("state.budgetBodyNoRev", { n: iterations })
      : t("state.budgetBody", { n: iterations, rev: `Rev.${String(revisionNumber).padStart(2, "0")}` });
  return (
    <div className="state-callout state-callout--warning" role="status">
      <Gauge className="state-callout__icon" size={20} aria-hidden="true" />
      <div>
        <p className="state-callout__title">{t("state.budget")}</p>
        <p className="state-callout__body">{body}</p>
        <div className="state-callout__actions">
          <button type="button" className="state-callout__button" onClick={onContinue}>
            {t("state.continue")}
          </button>
          <button type="button" className="state-callout__button" onClick={onStopHere}>
            {t("state.stopHere")}
          </button>
        </div>
      </div>
    </div>
  );
}
