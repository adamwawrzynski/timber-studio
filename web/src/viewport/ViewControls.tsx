import { Grid3x3, Keyboard, List, ZoomIn, ZoomOut } from "lucide-react";
import { t } from "../i18n/t";
import { VIEWS, type ViewName } from "./cameraMath";

interface Props {
  onView: (view: ViewName) => void;
  onZoom: (factor: number) => void;
  wireframe: boolean;
  onWireframe: () => void;
  onShortcuts: () => void;
  /** Rendered only when the app has a parts panel to open (Phase 5.1). */
  onTogglePartsList?: () => void;
}

export const ZOOM_IN = 0.8;
export const ZOOM_OUT = 1.25;

/** Right-hand controls: the six-face view selector (the "view cube"), zoom, appearance, parts list, shortcut help. */
export function ViewControls({ onView, onZoom, wireframe, onWireframe, onShortcuts, onTogglePartsList }: Props) {
  return (
    <div className="vp-controls">
      <div role="group" aria-label={t("view.group")} className="vp-cube">
        {VIEWS.map((view) => (
          <button key={view} type="button" className="vp-cube__face" aria-label={t(`view.${view}`)} onClick={() => onView(view)}>
            {t(`view.short.${view}`)}
          </button>
        ))}
      </div>
      <button type="button" className="vp-button" aria-label={t("view.zoomIn")} title={t("view.zoomIn")} onClick={() => onZoom(ZOOM_IN)}>
        <ZoomIn size={20} aria-hidden={true} />
      </button>
      <button type="button" className="vp-button" aria-label={t("view.zoomOut")} title={t("view.zoomOut")} onClick={() => onZoom(ZOOM_OUT)}>
        <ZoomOut size={20} aria-hidden={true} />
      </button>
      <button type="button" className="vp-button" aria-label={t("view.wireframe")} title={t("view.wireframe")} aria-pressed={wireframe} onClick={onWireframe}>
        <Grid3x3 size={20} aria-hidden={true} />
      </button>
      {onTogglePartsList && (
        <button type="button" className="vp-button" aria-label={t("view.partsList")} title={t("view.partsList")} onClick={onTogglePartsList}>
          <List size={20} aria-hidden={true} />
        </button>
      )}
      <button type="button" className="vp-button" aria-label={t("view.shortcuts")} title={t("view.shortcuts")} onClick={onShortcuts}>
        <Keyboard size={20} aria-hidden={true} />
      </button>
    </div>
  );
}
