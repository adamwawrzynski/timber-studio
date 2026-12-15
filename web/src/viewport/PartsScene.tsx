import { Edges, Html } from "@react-three/drei";
import { Lock } from "lucide-react";
import type { Part } from "../api/types";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";

// A tapered leg is a 4-sided frustum: a 4-segment cylinder turned 45 degrees is a unit square section.
const SQUARE_RADIUS = Math.SQRT1_2;
const turnQuarter = (g: { rotateY: (a: number) => unknown }) => g.rotateY(Math.PI / 4);

interface Props {
  parts: Part[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  /** Cross-fade: the outgoing scene is rendered non-interactive with a falling opacity. */
  opacity?: number;
  interactive?: boolean;
}

export function PartsScene({ parts, selectedId, onSelect, onClear, opacity = 1, interactive = true }: Props) {
  return (
    // A click that hits no child lands on the group's onPointerMissed -> clear the selection.
    <group onPointerMissed={interactive ? onClear : undefined}>
      {parts.map((part) => {
        const mesh = partToMesh(part);
        return (
          <mesh
            key={part.id}
            name={part.id}
            position={mesh.position}
            rotation={mesh.rotation}
            scale={mesh.kind === "tapered_leg" ? mesh.size : undefined}
            onClick={
              interactive
                ? (event) => {
                    event.stopPropagation();
                    onSelect(part.id);
                  }
                : undefined
            }
          >
            {mesh.kind === "cylinder" && <cylinderGeometry args={[mesh.size[0] / 2, mesh.size[0] / 2, mesh.size[1], 32]} />}
            {mesh.kind === "tapered_leg" && <cylinderGeometry args={[SQUARE_RADIUS, SQUARE_RADIUS * mesh.taper, 1, 4]} onUpdate={turnQuarter} />}
            {mesh.kind !== "cylinder" && mesh.kind !== "tapered_leg" && <boxGeometry args={mesh.size} />}
            <meshStandardMaterial color={mesh.color} transparent={opacity < 1} opacity={opacity} />
            {mesh.locked && <Edges color={sceneTheme.lock} lineWidth={2} dashed dashSize={0.02} gapSize={0.015} />}
            {mesh.locked && (
              <Html center position={[0, mesh.kind === "tapered_leg" ? 0.5 + 0.04 / mesh.size[1] : mesh.size[1] / 2 + 0.04, 0]} style={{ pointerEvents: "none" }}>
                <Lock size={16} aria-hidden={true} color={sceneTheme.lock} />
              </Html>
            )}
            {part.id === selectedId && <Edges color={sceneTheme.selection} lineWidth={3} />}
          </mesh>
        );
      })}
    </group>
  );
}
