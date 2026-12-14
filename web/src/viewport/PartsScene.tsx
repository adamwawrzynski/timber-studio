import { Edges } from "@react-three/drei";
import type { Part } from "../api/types";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";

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
            onClick={
              interactive
                ? (event) => {
                    event.stopPropagation();
                    onSelect(part.id);
                  }
                : undefined
            }
          >
            <boxGeometry args={mesh.size} />
            <meshStandardMaterial color={mesh.color} transparent={opacity < 1} opacity={opacity} />
            {part.id === selectedId && <Edges color={sceneTheme.selection} lineWidth={3} />}
          </mesh>
        );
      })}
    </group>
  );
}
