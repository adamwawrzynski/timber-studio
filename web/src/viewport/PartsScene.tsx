import { Edges } from "@react-three/drei";
import type { ReactNode } from "react";
import type { Part } from "../api/types";
import { LockMark } from "./LockMark";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";
import { pointOf, type SceneToolProps } from "./sceneProps";

// A tapered leg is a 4-sided frustum: a 4-segment cylinder turned 45 degrees is a unit square section.
const SQUARE_RADIUS = Math.SQRT1_2;
const turnQuarter = (g: { rotateY: (a: number) => unknown }) => g.rotateY(Math.PI / 4);

interface Props extends SceneToolProps {
  parts: Part[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  /** Cross-fade: the outgoing scene is rendered non-interactive with a falling opacity. */
  opacity?: number;
  interactive?: boolean;
  /** Extra children of each part's mesh (the diff overlay's outline). */
  decorate?: (part: Part) => ReactNode;
}

export function PartsScene({ parts, selectedId, onSelect, onClear, opacity = 1, interactive = true, offsetsMm, hiddenIds, wireframe, onSurfacePoint, onFocusPart, decorate }: Props) {
  return (
    // A click that hits no child lands on the group's onPointerMissed -> clear the selection.
    <group onPointerMissed={interactive ? onClear : undefined}>
      {parts.filter((part) => !hiddenIds?.has(part.id)).map((part) => {
        const mesh = partToMesh(part);
        const off = offsetsMm?.[part.id] ?? [0, 0, 0];
        return (
          <mesh
            key={part.id}
            name={part.id}
            position={[mesh.position[0] + off[0] / 1000, mesh.position[1] + off[1] / 1000, mesh.position[2] + off[2] / 1000]}
            rotation={mesh.rotation}
            scale={mesh.kind === "tapered_leg" ? mesh.size : undefined}
            onClick={
              interactive
                ? (event) => {
                    event.stopPropagation();
                    const point = pointOf(event);
                    if (point) onSurfacePoint?.(point);
                    onSelect(part.id);
                  }
                : undefined
            }
            onDoubleClick={
              interactive && onFocusPart
                ? (event) => {
                    event.stopPropagation();
                    onFocusPart(part.id);
                  }
                : undefined
            }
          >
            {mesh.kind === "cylinder" && <cylinderGeometry args={[mesh.size[0] / 2, mesh.size[0] / 2, mesh.size[1], 32]} />}
            {mesh.kind === "tapered_leg" && <cylinderGeometry args={[SQUARE_RADIUS, SQUARE_RADIUS * mesh.taper, 1, 4]} onUpdate={turnQuarter} />}
            {mesh.kind !== "cylinder" && mesh.kind !== "tapered_leg" && <boxGeometry args={mesh.size} />}
            <meshStandardMaterial color={mesh.color} transparent={opacity < 1} opacity={opacity} depthWrite={opacity >= 1} wireframe={wireframe} />
            {mesh.locked && <LockMark padlockAt={[0, mesh.kind === "tapered_leg" ? 0.5 + 0.04 / mesh.size[1] : mesh.size[1] / 2 + 0.04, 0]} />}
            {decorate?.(part)}
            {part.id === selectedId && <Edges color={sceneTheme.selection} lineWidth={3} />}
          </mesh>
        );
      })}
    </group>
  );
}
