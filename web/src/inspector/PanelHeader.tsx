import { ArrowLeft } from "lucide-react";
import { useEffect } from "react";
import { t } from "../i18n/t";
import "./inspector.css";

/** Header of a panel that replaces the chat. `opener` gets focus back once the panel is gone (the chat is visible again by then). */
export function PanelHeader({ titleId, title, onBack, opener }: { titleId: string; title: string; onBack: () => void; opener?: HTMLElement | null }) {
  useEffect(() => () => opener?.focus(), [opener]);
  return (
    <header className="pv-header">
      <button type="button" className="pv-btn" onClick={onBack}>
        <ArrowLeft aria-hidden={true} size={16} />
        {t("panel.back")}
      </button>
      <h2 id={titleId} className="pv-title">
        {title}
      </h2>
    </header>
  );
}
