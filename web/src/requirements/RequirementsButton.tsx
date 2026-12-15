import { ListChecks } from "lucide-react";
import { t } from "../i18n/t";
import "./requirements.css";

/** Top-bar button; `count` = requirements waiting for the user's decision. */
export function RequirementsButton({ count, onOpen }: { count: number; onOpen: (button: HTMLButtonElement) => void }) {
  return (
    <button
      type="button"
      className="req-button"
      aria-label={count > 0 ? t("req.button.count", { n: count }) : t("req.button")}
      title={t("req.button")}
      onClick={(e) => onOpen(e.currentTarget)}
    >
      <ListChecks aria-hidden="true" size={20} strokeWidth={1.75} />
      {count > 0 && <span className="req-button__badge">{count}</span>}
    </button>
  );
}
