import type { Part, Vec3 } from "../api/types";

export interface MeshSpec {
  kind: Part["kind"];
  /** Bottom section as a fraction of the top (1 except for tapered legs). */
  taper: number;
  locked: boolean;
  size: Vec3;
  position: Vec3;
  rotation: Vec3;
  color: string;
}

const mm = (v: Vec3): Vec3 => [v[0] / 1000, v[1] / 1000, v[2] / 1000];
const rad = (d: number): number => (d * Math.PI) / 180;

/** Part (mm, degrees, y up, position = box centre) -> three.js units (m, radians). */
export function partToMesh(part: Part): MeshSpec {
  const [rx, ry, rz] = part.rotation_deg;
  return {
    kind: part.kind,
    taper: part.taper_ratio ?? 1,
    locked: part.locked ?? false,
    size: mm(part.size_mm),
    position: mm(part.position_mm),
    rotation: [rad(rx), rad(ry), rad(rz)],
    color: part.color,
  };
}
