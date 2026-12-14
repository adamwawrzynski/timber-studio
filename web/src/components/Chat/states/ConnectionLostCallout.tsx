import { WifiOff } from "lucide-react";
import type { StreamStatus } from "../../../api/types";
import { t } from "../../../i18n/t";
import "./states.css";

interface Props {
  streamStatus: StreamStatus;
  onRetry: () => void;
  onStayOffline: () => void;
}

export function ConnectionLostCallout({ streamStatus, onRetry, onStayOffline }: Props) {
  if (streamStatus.state !== "lost") return null;
  return (
    <div className="state-callout state-callout--fail" role="status">
      <WifiOff className="state-callout__icon" size={20} aria-hidden="true" />
      <div>
        <p className="state-callout__title">{t("state.lost")}</p>
        <p className="state-callout__body">{t("state.lostBody")}</p>
        <div className="state-callout__actions">
          <button type="button" className="state-callout__button" onClick={onRetry}>
            {t("state.retryNow")}
          </button>
          <button type="button" className="state-callout__button" onClick={onStayOffline}>
            {t("state.stayOffline")}
          </button>
        </div>
      </div>
    </div>
  );
}
