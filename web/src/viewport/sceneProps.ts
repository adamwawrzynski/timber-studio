import type { Vec3 } from "../api/types";

/** Props shared by the boxes renderer (PartsScene) and the GLB renderer (GlbScene). */
export interface SceneToolProps {
  /** Explode displacement per part id, in mm (`explodeOffsets`); absent = assembled. */
  offsetsMm?: Record<string, Vec3>;
  /** Parts that are not drawn (isolate / hide). */
  hiddenIds?: ReadonlySet<string>;
  wireframe?: boolean;
  /** The surface point (metres) under a click, reported just before `onSelect` (Measure tool). */
  onSurfacePoint?: (point: Vec3) => void;
  /** Double-click on a part (camera focus). */
  onFocusPart?: (id: string) => void;
}

interface PointerEventLike {
  stopPropagation: () => void;
  point?: { toArray: () => number[] };
}

export const pointOf = (event: PointerEventLike): Vec3 | null => (event.point ? (event.point.toArray() as Vec3) : null);
