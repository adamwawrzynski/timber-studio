import { Gauge } from "lucide-react";
import { t } from "../i18n/t";
import "./settings.css";

export function BudgetMeter({ used, limit }: { used: number; limit: number }) {
  const label = t("settings.meter", { used, limit });
  return (
    <div className="budget-meter">
      <Gauge size={16} aria-hidden="true" />
      <span className="budget-meter__text">{label}</span>
      <div
        className="budget-meter__bar"
        role="progressbar"
        aria-label={t("settings.budgetMeter")}
        aria-valuemin={0}
        aria-valuemax={limit}
        aria-valuenow={Math.min(used, limit)}
        aria-valuetext={label}
      >
        <div className="budget-meter__fill" style={{ width: `${limit > 0 ? Math.min(100, (used / limit) * 100) : 0}%` }} />
      </div>
    </div>
  );
}
