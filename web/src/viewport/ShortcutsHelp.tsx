import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import { t } from "../i18n/t";

const ROWS: [keys: string, label: string][] = [
  ["V", "shortcuts.select"],
  ["F", "shortcuts.fit"],
  ["I", "shortcuts.isolate"],
  ["H", "shortcuts.hide"],
  ["L", "shortcuts.lock"],
  ["1 – 6", "shortcuts.views"],
  ["Esc", "shortcuts.clear"],
  ["?", "shortcuts.help"],
  ["← ↑ → ↓", "shortcuts.orbit"],
  ["+ −", "shortcuts.zoom"],
  ["Tab", "shortcuts.tab"],
];

interface Props {
  enabled: boolean;
  onEnabled: (enabled: boolean) => void;
  onClose: () => void;
}

/** Non-modal help card; Escape is handled by the viewport so the same key works while it is open. */
export function ShortcutsHelp({ enabled, onEnabled, onClose }: Props) {
  const titleId = useId();
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => panel.current?.focus(), []);
  return (
    <div role="dialog" aria-labelledby={titleId} tabIndex={-1} ref={panel} className="vp-help">
      <div className="vp-help__head">
        <h2 id={titleId}>{t("shortcuts.title")}</h2>
        <button type="button" className="vp-button" aria-label={t("shortcuts.close")} onClick={onClose}>
          <X size={20} aria-hidden={true} />
        </button>
      </div>
      <dl className="vp-help__list">
        {ROWS.map(([keys, label]) => (
          <div key={keys}>
            <dt>
              <kbd>{keys}</kbd>
            </dt>
            <dd>{t(label)}</dd>
          </div>
        ))}
      </dl>
      <label className="vp-help__switch">
        <input type="checkbox" checked={enabled} onChange={(event) => onEnabled(event.target.checked)} />
        {t("shortcuts.enable")}
      </label>
    </div>
  );
}
