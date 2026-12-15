import { Html, Line } from "@react-three/drei";
import type { Part, Vec3 } from "../api/types";
import { dimensionLines } from "./dimensionLines";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";

const AXIS = ["X", "Y", "Z"] as const;
const mid = (a: Vec3, b: Vec3): Vec3 => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];

/** All three dimensions of the selected part, drawn on it with extension lines; follows the part's pose and explode offset. */
export function Dimensions({ part, offsetMm = [0, 0, 0] }: { part: Part; offsetMm?: Vec3 }) {
  const { position, rotation } = partToMesh(part);
  return (
    <group position={[position[0] + offsetMm[0] / 1000, position[1] + offsetMm[1] / 1000, position[2] + offsetMm[2] / 1000]} rotation={rotation}>
      {dimensionLines(part.size_mm).map((d) => (
        <group key={d.axis}>
          {/* depthTest off: the lines stay readable through the part itself */}
          <Line points={[d.from, d.to]} color={sceneTheme.dimension} lineWidth={2} depthTest={false} renderOrder={10} />
          {d.extensions.map((points, i) => (
            <Line key={i} points={points} color={sceneTheme.dimension} lineWidth={1} depthTest={false} renderOrder={10} />
          ))}
          <Html position={mid(d.from, d.to)} center className="dimension-label" data-axis={AXIS[d.axis]}>
            {d.mm} mm
          </Html>
        </group>
      ))}
    </group>
  );
}
