import { Edges } from "@react-three/drei";
import { useEffect, useMemo, useState } from "react";
import { Box3, type Material, type Mesh, type Object3D } from "three";
import { LockMark } from "./LockMark";
import { cloneModel } from "./modelCache";
import { sceneTheme } from "./sceneTheme";
import { pointOf, type SceneToolProps } from "./sceneProps";

interface Props extends SceneToolProps {
  /** A parsed model from `loadRevisionModel`: top-level nodes are meshes named by part id. */
  model: Object3D;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  opacity?: number;
  interactive?: boolean;
  /** Parts drawn with the lock mark (dashed outline + padlock). */
  lockedIds?: ReadonlySet<string>;
}

/** Padlock spot in the node's local space: above the top-centre of its vertices (which are world-space in the GLB). */
const padlockAbove = (node: Object3D): [number, number, number] => {
  const box = new Box3().setFromObject(node);
  return [(box.min.x + box.max.x) / 2, box.max.y + 0.04, (box.min.z + box.max.z) / 2];
};

const materialsOf = (node: Object3D): Material[] => {
  const found: Material[] = [];
  node.traverse((n) => {
    const mesh = n as Mesh;
    if (mesh.isMesh) found.push(...(Array.isArray(mesh.material) ? mesh.material : [mesh.material]));
  });
  return found;
};

/** Fasteners (dowels, screws, tenons) are nodes named `joint:<id>`: drawn, but never selected like a part. */
const isFastener = (node: Object3D) => node.name.startsWith("joint:");

/** The revision's GLB: one node per part (node name = part id), same selection and outline rules as the boxes. */
export function GlbScene({ model, selectedId, onSelect, onClear, opacity = 1, interactive = true, offsetsMm, hiddenIds, wireframe, onSurfacePoint, onFocusPart, lockedIds }: Props) {
  // Primitives re-parent their object, so the node list is captured once per cloned scene.
  const nodes = useMemo(() => [...cloneModel(model).children], [model]);
  // Measured once per cloned scene, before any explode offset moves a node.
  const padlocks = useMemo(() => new Map(nodes.map((n) => [n.name, padlockAbove(n)] as const)), [nodes]);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  useEffect(() => {
    for (const material of nodes.flatMap(materialsOf)) {
      material.transparent = opacity < 1;
      material.opacity = opacity;
      material.depthWrite = opacity >= 1; // see-through parts must not hide the ones behind them
    }
  }, [nodes, opacity]);

  useEffect(() => {
    for (const material of nodes.flatMap(materialsOf)) (material as Material & { wireframe?: boolean }).wireframe = wireframe === true;
  }, [nodes, wireframe]);

  useEffect(() => {
    // GLB vertices are in world space, so a node's own position is the explode displacement.
    for (const node of nodes) node.position.set(...((offsetsMm?.[node.name] ?? [0, 0, 0]).map((v) => v / 1000) as [number, number, number]));
  }, [nodes, offsetsMm]);

  return (
    <group onPointerMissed={interactive ? onClear : undefined}>
      {nodes.filter((node) => !isFastener(node) && !hiddenIds?.has(node.name)).map((node) => (
        <primitive
          key={node.uuid}
          object={node}
          onClick={
            interactive
              ? (event: { stopPropagation: () => void; point?: { toArray: () => number[] } }) => {
                  event.stopPropagation();
                  const point = pointOf(event);
                  if (point) onSurfacePoint?.(point);
                  onSelect(node.name);
                }
              : undefined
          }
          onDoubleClick={
            interactive && onFocusPart
              ? (event: { stopPropagation: () => void }) => {
                  event.stopPropagation();
                  onFocusPart(node.name);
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
          {lockedIds?.has(node.name) && <LockMark padlockAt={padlocks.get(node.name)!} />}
          {node.name === selectedId ? (
            <Edges color={sceneTheme.selection} lineWidth={3} />
          ) : (
            node.name === hoveredId && <Edges color={sceneTheme.hover} lineWidth={1} />
          )}
        </primitive>
      ))}
      {nodes.filter(isFastener).map((node) => (
        <primitive key={node.uuid} object={node} />
      ))}
    </group>
  );
}
