import type { Part, Vec3 } from "../api/types";

/**
 * Per-part displacement in mm for the Assembled <-> Exploded slider: the vector from the assembly centre
 * (centre of the parts' position bounds) to each part's centre, scaled by `factor`. Factor 0 gives exact zeros.
 */
export function explodeOffsets(parts: Part[], factor: number): Record<string, Vec3> {
  const axis = (i: 0 | 1 | 2) => parts.map((p) => p.position_mm[i]);
  const centre = [0, 1, 2].map((i) => (Math.min(...axis(i as 0 | 1 | 2)) + Math.max(...axis(i as 0 | 1 | 2))) / 2);
  return Object.fromEntries(
    parts.map((p) => [p.id, p.position_mm.map((v, i) => (v - centre[i]!) * factor + 0) as Vec3]), // "+ 0" turns -0 into 0
  );
}

/** `base` plus `extra` per part id (absent entries add nothing). */
export function addOffsets(base: Record<string, Vec3>, extra?: Record<string, Vec3>): Record<string, Vec3> {
  if (!extra) return base;
  return Object.fromEntries(Object.entries(base).map(([id, o]) => [id, o.map((v, i) => v + (extra[id]?.[i] ?? 0)) as Vec3]));
}
