import { Box3, Euler, Vector3 } from "three";
import type { Part, Vec3 } from "../api/types";
import { partToMesh } from "./partToMesh";

/** Axis-aligned bounds of the parts' boxes in metres (rotation applied); null when there are no parts. */
export function boundsOf(parts: Part[]): { min: Vec3; max: Vec3; center: Vec3 } | null {
  if (parts.length === 0) return null;
  const box = new Box3();
  for (const part of parts) {
    const { size, position, rotation } = partToMesh(part);
    const euler = new Euler(...rotation, "XYZ");
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
      box.expandByPoint(new Vector3((sx * size[0]) / 2, (sy * size[1]) / 2, (sz * size[2]) / 2).applyEuler(euler).add(new Vector3(...position)));
    }
  }
  const center = box.getCenter(new Vector3());
  return { min: box.min.toArray(), max: box.max.toArray(), center: center.toArray() };
}
