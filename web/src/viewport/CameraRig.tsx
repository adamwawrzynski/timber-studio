import { useThree } from "@react-three/fiber";
import { type MutableRefObject, useEffect } from "react";
import { type PerspectiveCamera, Vector3 } from "three";
import type { OrbitControls as OrbitControlsImpl } from "three/examples/jsm/controls/OrbitControls.js";
import type { Part, Vec3 } from "../api/types";
import { type CameraGoal, fitCamera, focusCamera, orbitPose, panPose, viewPose, type ViewName, zoomDistance } from "./cameraMath";

/** Imperative camera moves for the toolbar, view controls and keyboard. Every move jumps (no easing: reduced motion safe). */
export interface RigApi {
  fit: (parts: Part[]) => void;
  focus: (part: Part) => void;
  view: (view: ViewName, parts: Part[]) => void;
  zoom: (factor: number) => void;
  /** Azimuth / polar change in radians. */
  orbit: (dTheta: number, dPhi: number) => void;
  /** Fractions of the current camera distance along the camera's right / up axes. */
  pan: (dx: number, dy: number) => void;
}

export function CameraRig({ rigRef }: { rigRef: MutableRefObject<RigApi | null> }) {
  const camera = useThree((s) => s.camera) as PerspectiveCamera;
  const controls = useThree((s) => s.controls) as OrbitControlsImpl | null;

  useEffect(() => {
    const target = (): Vec3 => (controls ? (controls.target.toArray() as Vec3) : [0, 0.4, 0]);
    const place = (position: Vec3, look: Vec3) => {
      camera.position.set(...position);
      controls?.target.set(...look);
      controls?.update();
    };
    const dir = () => camera.position.clone().sub(new Vector3(...target())).normalize();
    const along = (goal: CameraGoal) => place(dir().multiplyScalar(goal.distance).add(new Vector3(...goal.target)).toArray(), goal.target);
    rigRef.current = {
      fit: (parts) => along(fitCamera(parts, camera.fov)),
      focus: (part) => along(focusCamera(part, camera.fov)),
      view: (view, parts) => {
        const goal = fitCamera(parts, camera.fov);
        place(viewPose(view, goal.target, goal.distance), goal.target);
      },
      zoom: (factor) => {
        const look = target();
        const distance = camera.position.distanceTo(new Vector3(...look));
        place(dir().multiplyScalar(zoomDistance(distance, factor)).add(new Vector3(...look)).toArray(), look);
      },
      orbit: (dTheta, dPhi) => place(orbitPose(camera.position.toArray() as Vec3, target(), dTheta, dPhi), target()),
      pan: (dx, dy) => {
        const distance = camera.position.distanceTo(new Vector3(...target()));
        const moved = panPose(camera.position.toArray() as Vec3, target(), dx * distance, dy * distance);
        place(moved.position, moved.target);
      },
    };
    return () => {
      rigRef.current = null;
    };
  }, [camera, controls, rigRef]);
  return null;
}
