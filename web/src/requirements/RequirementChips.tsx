import { t } from "../i18n/t";
import type { Requirement } from "./types";
import "./requirements.css";

export function RequirementChips({ requirements, onOpen }: { requirements: Requirement[]; onOpen: (chip: HTMLButtonElement) => void }) {
  if (requirements.length === 0) return null;
  return (
    <ul className="req-chips" aria-label={t("req.chips")}>
      {requirements.map((r) => (
        <li key={r.id}>
          <button type="button" className="req-chip" aria-label={t("req.chipAria", { text: r.text })} onClick={(e) => onOpen(e.currentTarget)}>
            {r.text}
          </button>
        </li>
      ))}
    </ul>
  );
}
