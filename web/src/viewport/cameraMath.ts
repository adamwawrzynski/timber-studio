import { MOUSE, Spherical, Vector3 } from "three";
import type { Part, Vec3 } from "../api/types";
import { boundsOf } from "./partBounds";

export type Tool = "select" | "orbit" | "pan" | "measure";
export const VIEWS = ["front", "back", "left", "right", "top", "bottom"] as const;
export type ViewName = (typeof VIEWS)[number];

/** OrbitControls button mapping per tool: the left button follows the tool, right always pans and the wheel zooms. */
export function mouseButtonsFor(tool: Tool): { LEFT?: MOUSE; MIDDLE: MOUSE; RIGHT: MOUSE } {
  const left = tool === "pan" ? MOUSE.PAN : tool === "measure" ? undefined : MOUSE.ROTATE;
  return { LEFT: left, MIDDLE: MOUSE.DOLLY, RIGHT: MOUSE.PAN };
}

export interface CameraGoal {
  target: Vec3;
  distance: number;
}

const DEFAULT_GOAL: CameraGoal = { target: [0, 0.4, 0], distance: 3 };
const MIN_DISTANCE = 0.2;
const MAX_DISTANCE = 20;

/** Target = bounds centre; distance puts the bounding sphere inside the vertical field of view. */
export function fitCamera(parts: Part[], fovDeg: number): CameraGoal {
  const bounds = boundsOf(parts);
  if (!bounds) return DEFAULT_GOAL;
  const radius = new Vector3(...bounds.max).sub(new Vector3(...bounds.min)).length() / 2;
  const distance = Math.min(MAX_DISTANCE, Math.max(MIN_DISTANCE, radius / Math.sin((fovDeg / 2) * (Math.PI / 180))));
  return { target: bounds.center, distance };
}

export const focusCamera = (part: Part, fovDeg: number): CameraGoal => fitCamera([part], fovDeg);

// Direction from the target to the camera. top/bottom lean a hair so "up" stays defined.
const DIRECTIONS: Record<ViewName, Vec3> = {
  front: [0, 0, 1],
  back: [0, 0, -1],
  left: [-1, 0, 0],
  right: [1, 0, 0],
  top: [0, 1, 0.0001],
  bottom: [0, -1, 0.0001],
};

export function viewPose(view: ViewName, target: Vec3, distance: number): Vec3 {
  const dir = new Vector3(...DIRECTIONS[view]).normalize().multiplyScalar(distance);
  return dir.add(new Vector3(...target)).toArray();
}

export const zoomDistance = (current: number, factor: number): number => Math.min(MAX_DISTANCE, Math.max(MIN_DISTANCE, current * factor));

/** Camera position after orbiting around `target` by azimuth `dTheta` and polar `dPhi` (radians). */
export function orbitPose(position: Vec3, target: Vec3, dTheta: number, dPhi: number): Vec3 {
  const offset = new Vector3(...position).sub(new Vector3(...target));
  const s = new Spherical().setFromVector3(offset);
  s.theta += dTheta;
  s.phi = Math.min(Math.PI - 0.01, Math.max(0.01, s.phi + dPhi));
  return offset.setFromSpherical(s).add(new Vector3(...target)).toArray();
}

/** Moves camera and target together along the camera's right (dx) and up (dy) axes, in metres. */
export function panPose(position: Vec3, target: Vec3, dx: number, dy: number): { position: Vec3; target: Vec3 } {
  const pos = new Vector3(...position);
  const tgt = new Vector3(...target);
  const forward = tgt.clone().sub(pos).normalize();
  const right = forward.clone().cross(new Vector3(0, 1, 0)).normalize();
  const up = right.clone().cross(forward).normalize();
  const move = right.multiplyScalar(dx).add(up.multiplyScalar(dy));
  return { position: pos.add(move).toArray(), target: tgt.add(move).toArray() };
}
