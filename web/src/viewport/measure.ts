import type { Part, Vec3 } from "../api/types";
import { boundsOf } from "./partBounds";

const round1 = (mm: number) => Math.round(mm * 10) / 10;

/** Distance between two picked points (metres in, millimetres out, one decimal). */
export const distanceMm = (a: Vec3, b: Vec3): number => round1(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) * 1000);

/** Shortest distance between the axis-aligned bounding boxes of two parts, in mm (0 when they touch or overlap). */
export function partGapMm(a: Part, b: Part): number {
  const [ba, bb] = [boundsOf([a])!, boundsOf([b])!];
  const gap = [0, 1, 2].map((i) => Math.max(0, ba.min[i]! - bb.max[i]!, bb.min[i]! - ba.max[i]!));
  return round1(Math.hypot(...gap) * 1000);
}
