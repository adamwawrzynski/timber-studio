import { X } from "lucide-react";
import type { Part } from "../api/types";
import { t } from "../i18n/t";

export function SelectionCard({ part, onClear, onAsk }: { part: Part; onClear: () => void; onAsk?: () => void }) {
  const [x, y, z] = part.size_mm;
  return (
    <div className="selection-card">
      <div className="selection-card__head">
        <strong>{part.name}</strong>
        <button type="button" className="selection-card__close" aria-label={t("selection.clear")} onClick={onClear}>
          <X size={20} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </div>
      <code className="selection-card__id">{part.id}</code>
      <dl className="selection-card__meta">
        <dt>{t("selection.material")}</dt>
        <dd>{part.material}</dd>
        <dt>{t("selection.size")}</dt>
        <dd>{`${x} × ${y} × ${z} mm`}</dd>
      </dl>
      {onAsk && (
        <button type="button" className="selection-card__ask" onClick={onAsk}>
          {t("selection.askAbout")}
        </button>
      )}
    </div>
  );
}
