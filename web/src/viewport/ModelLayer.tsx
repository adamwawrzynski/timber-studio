import { useMemo } from "react";
import type { Part } from "../api/types";
import { GlbScene } from "./GlbScene";
import { PartsScene } from "./PartsScene";
import type { SceneToolProps } from "./sceneProps";
import { type LoadModel, useRevisionModel } from "./useRevisionModel";

/** What the viewport shows for one revision: its parts, and where its GLB lives. */
export interface SceneLayer {
  parts: Part[];
  projectId?: string | null;
  revisionNumber?: number | null;
}

interface Props extends SceneToolProps {
  layer: SceneLayer;
  loadModel?: LoadModel;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  opacity?: number;
  interactive?: boolean;
}

/** The revision's GLB when it is ready, the boxes from the parts JSON while it loads or when it is unavailable. */
export function ModelLayer({ layer, loadModel, ...scene }: Props) {
  const model = useRevisionModel(layer.projectId, layer.revisionNumber, loadModel);
  const lockedIds = useMemo(() => new Set(layer.parts.filter((p) => p.locked).map((p) => p.id)), [layer.parts]);
  return model ? <GlbScene model={model} lockedIds={lockedIds} {...scene} /> : <PartsScene parts={layer.parts} {...scene} />;
}
