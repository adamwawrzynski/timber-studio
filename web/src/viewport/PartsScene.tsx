import { Edges } from "@react-three/drei";
import type { Part } from "../api/types";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";
import { pointOf, type SceneToolProps } from "./sceneProps";

interface Props extends SceneToolProps {
  parts: Part[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  /** Cross-fade: the outgoing scene is rendered non-interactive with a falling opacity. */
  opacity?: number;
  interactive?: boolean;
}

export function PartsScene({ parts, selectedId, onSelect, onClear, opacity = 1, interactive = true, offsetsMm, hiddenIds, wireframe, onSurfacePoint, onFocusPart }: Props) {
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
            <boxGeometry args={mesh.size} />
            <meshStandardMaterial color={mesh.color} transparent={opacity < 1} opacity={opacity} wireframe={wireframe} />
            {part.id === selectedId && <Edges color={sceneTheme.selection} lineWidth={3} />}
          </mesh>
        );
      })}
    </group>
  );
}
