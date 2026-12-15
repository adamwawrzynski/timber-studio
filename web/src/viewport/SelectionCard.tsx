import { Lock, LockOpen, X } from "lucide-react";
import type { Part } from "../api/types";
import { t } from "../i18n/t";

export function SelectionCard({ part, onClear, onAsk, onToggleLock }: { part: Part; onClear: () => void; onAsk?: () => void; onToggleLock?: (locked: boolean) => void }) {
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
      {part.locked && (
        <span className="selection-card__locked">
          <Lock size={16} aria-hidden={true} />
          {t("selection.locked")}
        </span>
      )}
      <dl className="selection-card__meta">
        <dt>{t("selection.material")}</dt>
        <dd>{part.material}</dd>
        <dt>{t("selection.size")}</dt>
        <dd>{`${x} × ${y} × ${z} mm`}</dd>
      </dl>
      {onToggleLock && (
        <button type="button" className="selection-card__ask" onClick={() => onToggleLock(!part.locked)}>
          {part.locked ? <LockOpen size={16} aria-hidden={true} /> : <Lock size={16} aria-hidden={true} />}
          {part.locked ? t("selection.unlock") : t("selection.lock")}
        </button>
      )}
      {onAsk && (
        <button type="button" className="selection-card__ask" onClick={onAsk}>
          {t("selection.askAbout")}
        </button>
      )}
    </div>
  );
}
