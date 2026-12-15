import { ShieldQuestion } from "lucide-react";
import { t } from "../i18n/t";
import type { SettingsApi } from "./api";
import "../components/Chat/states/states.css";

export function ApprovalCallout({ projectId, api, onContinue }: { projectId: string; api: Pick<SettingsApi, "grantApproval">; onContinue: () => void }) {
  const approve = async () => {
    await api.grantApproval(projectId);
    onContinue();
  };
  return (
    <div className="state-callout state-callout--warning" role="status">
      <ShieldQuestion className="state-callout__icon" size={20} aria-hidden="true" />
      <div>
        <p className="state-callout__title">{t("settings.approval.title")}</p>
        <p className="state-callout__body">{t("settings.approval.body")}</p>
        <div className="state-callout__actions">
          <button type="button" className="state-callout__button" onClick={() => void approve()}>
            {t("settings.approval.button")}
          </button>
        </div>
      </div>
    </div>
  );
}
