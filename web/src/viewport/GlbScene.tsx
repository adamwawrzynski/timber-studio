import { Edges } from "@react-three/drei";
import { useEffect, useMemo, useState } from "react";
import type { Material, Mesh, Object3D } from "three";
import { cloneModel } from "./modelCache";
import { sceneTheme } from "./sceneTheme";

interface Props {
  /** A parsed model from `loadRevisionModel`: top-level nodes are meshes named by part id. */
  model: Object3D;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  opacity?: number;
  interactive?: boolean;
}

const materialsOf = (node: Object3D): Material[] => {
  const found: Material[] = [];
  node.traverse((n) => {
    const mesh = n as Mesh;
    if (mesh.isMesh) found.push(...(Array.isArray(mesh.material) ? mesh.material : [mesh.material]));
  });
  return found;
};

/** The revision's GLB: one node per part (node name = part id), same selection and outline rules as the boxes. */
export function GlbScene({ model, selectedId, onSelect, onClear, opacity = 1, interactive = true }: Props) {
  // Primitives re-parent their object, so the node list is captured once per cloned scene.
  const nodes = useMemo(() => [...cloneModel(model).children], [model]);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  useEffect(() => {
    for (const material of nodes.flatMap(materialsOf)) {
      material.transparent = opacity < 1;
      material.opacity = opacity;
    }
  }, [nodes, opacity]);

  return (
    <group onPointerMissed={interactive ? onClear : undefined}>
      {nodes.map((node) => (
        <primitive
          key={node.uuid}
          object={node}
          onClick={
            interactive
              ? (event: { stopPropagation: () => void }) => {
                  event.stopPropagation();
                  onSelect(node.name);
                }
              : undefined
          }
          onPointerOver={
            interactive
              ? (event: { stopPropagation: () => void }) => {
                  event.stopPropagation();
                  setHoveredId(node.name);
                }
              : undefined
          }
          onPointerOut={interactive ? () => setHoveredId((id) => (id === node.name ? null : id)) : undefined}
        >
          {node.name === selectedId ? (
            <Edges color={sceneTheme.selection} lineWidth={3} />
          ) : (
            node.name === hoveredId && <Edges color={sceneTheme.hover} lineWidth={1} />
          )}
        </primitive>
      ))}
    </group>
  );
}
