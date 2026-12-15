import { Settings } from "lucide-react";
import { forwardRef } from "react";
import { t } from "../i18n/t";
import "./settings.css";

export const SettingsButton = forwardRef<HTMLButtonElement, { onOpen: () => void }>(function SettingsButton({ onOpen }, ref) {
  return (
    <button ref={ref} type="button" className="settings-button" aria-label={t("settings.open")} title={t("settings.open")} onClick={onOpen}>
      <Settings size={20} aria-hidden="true" />
    </button>
  );
});
