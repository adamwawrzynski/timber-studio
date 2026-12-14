import { RefreshCw } from "lucide-react";
import type { StreamStatus } from "../../../api/types";
import { t } from "../../../i18n/t";
import "./states.css";

/** Attempt limit shared with the stream client (WEB-FRONTEND-012). */
export const MAX_ATTEMPTS = 5;

export function ReconnectingBanner({ streamStatus }: { streamStatus: StreamStatus }) {
  if (streamStatus.state !== "reconnecting") return null;
  return (
    <div className="state-callout state-callout--info" aria-live="polite">
      <RefreshCw className="state-callout__icon" size={20} aria-hidden="true" />
      <div>
        <p className="state-callout__title">{t("state.reconnecting")}</p>
        <p className="state-callout__body">
          {t("state.reconnectingBody")} {t("state.attempt", { n: streamStatus.attempt, max: MAX_ATTEMPTS })}
        </p>
      </div>
    </div>
  );
}
