import { useEffect, useState } from "react";
import type { Object3D } from "three";
import { loadRevisionModel } from "./modelCache";

export type LoadModel = (projectId: string, number: number) => Promise<Object3D | null>;

/** The GLB scene of a revision once it is ready; null while loading, when unavailable (503) or without a project/revision. */
export function useRevisionModel(projectId: string | null | undefined, number: number | null | undefined, load: LoadModel = loadRevisionModel) {
  const key = projectId != null && number != null ? `${projectId}:${number}` : null;
  const [loaded, setLoaded] = useState<{ key: string; model: Object3D } | null>(null);
  useEffect(() => {
    if (key === null) return;
    let current = true;
    load(projectId as string, number as number).then((model) => {
      if (current && model) setLoaded({ key, model });
    });
    return () => {
      current = false;
    };
  }, [key, projectId, number, load]);
  return loaded?.key === key ? loaded.model : null;
}
