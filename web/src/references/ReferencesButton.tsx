import { Images } from "lucide-react";
import { t } from "../i18n/t";
import "./references.css";

export function ReferencesButton({ count, onOpen }: { count: number; onOpen: (button: HTMLButtonElement) => void }) {
  return (
    <button type="button" className="references-button" aria-label={t("references.open")} onClick={(e) => onOpen(e.currentTarget)}>
      <Images aria-hidden="true" size={20} strokeWidth={1.75} />
      {count > 0 && <span className="references-button__count">{count}</span>}
    </button>
  );
}
