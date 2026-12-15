import { PlayCircle } from "lucide-react";
import type { Config } from "../api/types";
import { t } from "../i18n/t";
import "../components/Chat/states/states.css";

export function LiveAgentOffNotice({ config }: { config: Config | null }) {
  if (config?.capabilities?.live_agent !== false) return null;
  return (
    <div className="state-callout state-callout--info" role="status">
      <PlayCircle className="state-callout__icon" size={20} aria-hidden="true" />
      <p className="state-callout__body">{t("settings.liveOff")}</p>
    </div>
  );
}
