import { ListChecks } from "lucide-react";
import { t } from "../i18n/t";
import "./requirements.css";

/** Top-bar button; `total` = all requirements, `unreviewed` = those waiting for the user's decision. */
export function RequirementsButton({ total, unreviewed, onOpen }: { total: number; unreviewed: number; onOpen: (button: HTMLButtonElement) => void }) {
  return (
    <button
      type="button"
      className={unreviewed > 0 ? "req-button req-button--attention" : "req-button"}
      aria-label={unreviewed > 0 ? t("req.button.unreviewed", { total, n: unreviewed }) : total > 0 ? t("req.button.count", { total }) : t("req.button")}
      title={t("req.button")}
      onClick={(e) => onOpen(e.currentTarget)}
    >
      <ListChecks aria-hidden="true" size={20} strokeWidth={1.75} />
      {total > 0 && <span className="req-button__badge">{total}</span>}
    </button>
  );
}
