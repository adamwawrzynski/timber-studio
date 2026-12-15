import { t } from "../i18n/t";

/** Assembled (0) <-> Exploded (1). Reduced motion gets coarse steps, so the model moves in jumps, not a smooth sweep. */
export function ExplodeSlider({ value, onChange, reducedMotion }: { value: number; onChange: (value: number) => void; reducedMotion: boolean }) {
  return (
    <div className="vp-explode">
      <span aria-hidden={true}>{t("explode.assembled")}</span>
      <input
        type="range"
        min={0}
        max={1}
        step={reducedMotion ? 0.25 : 0.01}
        value={value}
        aria-label={t("explode.label")}
        aria-valuetext={value === 0 ? t("explode.assembled") : t("explode.exploded", { pct: Math.round(value * 100) })}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <span aria-hidden={true}>{t("explode.exploded", { pct: 100 })}</span>
    </div>
  );
}
