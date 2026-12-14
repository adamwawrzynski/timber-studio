import { KeyRound } from "lucide-react";
import type { Config } from "../../../api/types";
import { t } from "../../../i18n/t";
import "./states.css";

export function NoKeyCallout({ config }: { config: Config | null }) {
  if (config?.has_key !== false) return null;
  return (
    <div className="state-callout state-callout--warning" role="status">
      <KeyRound className="state-callout__icon" size={20} aria-hidden="true" />
      <div>
        <p className="state-callout__title">{t("state.noKey")}</p>
        <p className="state-callout__body">{t("state.noKeyHint")}</p>
      </div>
    </div>
  );
}
