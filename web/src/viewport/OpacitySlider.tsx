import { t } from "../i18n/t";

export const MIN_OPACITY = 0.1; // never fully invisible, so the model cannot be lost

/** See-through model: lets you look at parts hidden inside others (dowels, joints). */
export function OpacitySlider({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return (
    <div className="vp-explode vp-opacity">
      <span aria-hidden={true}>{t("opacity.label")}</span>
      <input
        type="range"
        min={MIN_OPACITY}
        max={1}
        step={0.05}
        value={value}
        aria-label={t("opacity.label")}
        aria-valuetext={`${Math.round(value * 100)}%`}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <span aria-hidden={true}>{Math.round(value * 100)}%</span>
    </div>
  );
}
