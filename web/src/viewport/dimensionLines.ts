import type { Vec3 } from "../api/types";

export interface DimensionLine {
  /** Axis of the part's own box the dimension measures. */
  axis: 0 | 1 | 2;
  /** Ends of the dimension line, in the part's local space (metres, box centre = origin). */
  from: Vec3;
  to: Vec3;
  /** Extension lines from the box corners out to the two ends of the dimension line. */
  extensions: [Vec3, Vec3][];
  mm: number;
}

/**
 * The three dimensions (length along local X, Y, Z) of a box, each drawn outside the box with extension
 * lines showing which edges it measures. X runs along the bottom-front edge, Y up the front-right edge,
 * Z along the bottom-right edge, so the three never cross.
 */
export function dimensionLines(sizeMm: Vec3): DimensionLine[] {
  const half = sizeMm.map((v) => v / 2000) as Vec3;
  const gap = Math.max(0.03, 0.15 * Math.max(...half) * 2);
  // [axis, the two perpendicular axes' signs]: where on the box the dimension sits.
  const place: [0 | 1 | 2, Vec3][] = [[0, [0, -1, 1]], [1, [1, 0, 1]], [2, [1, -1, 0]]];
  return place.map(([axis, side]) => {
    const at = (along: number, out: number): Vec3 =>
      [0, 1, 2].map((i) => (i === axis ? along * half[i]! : side[i]! * (half[i]! + out))) as Vec3;
    return {
      axis,
      from: at(-1, gap),
      to: at(1, gap),
      extensions: [[at(-1, 0), at(-1, gap)], [at(1, 0), at(1, gap)]],
      mm: sizeMm[axis],
    };
  });
}
