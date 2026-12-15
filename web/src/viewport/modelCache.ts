import type { Group, Material, Mesh, Object3D } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

type FetchFn = (url: string) => Promise<Response>;

export const modelUrl = (projectId: string, number: number) => `/api/projects/${projectId}/revisions/${number}/model.glb`;

// A revision's GLB is immutable, so a parsed scene is kept per (project, revision number). Failures are dropped.
const cache = new Map<string, Promise<Group | null>>();

export const clearModelCache = () => cache.clear();

function parse(buffer: ArrayBuffer): Promise<Group> {
  return new Promise((resolve, reject) => new GLTFLoader().parse(buffer, "", (gltf) => resolve(gltf.scene), reject));
}

async function fetchModel(projectId: string, number: number, fetchFn: FetchFn): Promise<Group | null> {
  try {
    const response = await fetchFn(modelUrl(projectId, number));
    if (!response.ok) return null; // 503 = no geometry kernel: the caller falls back to boxes
    return await parse(await response.arrayBuffer());
  } catch {
    return null; // network or parse failure: same silent fallback
  }
}

/** The parsed GLB scene of a revision (top-level nodes are named by part id), or null when it is unavailable. */
export function loadRevisionModel(projectId: string, number: number, fetchFn: FetchFn = (url) => fetch(url)): Promise<Group | null> {
  const key = `${projectId}:${number}`;
  let model = cache.get(key);
  if (!model) {
    model = fetchModel(projectId, number, fetchFn);
    cache.set(key, model);
    void model.then((m) => m === null && cache.delete(key));
  }
  return model;
}

/** A private copy of a cached scene: geometry is shared, materials are not (highlight and opacity never leak back). */
export function cloneModel(root: Object3D): Object3D {
  const copy = root.clone(true);
  copy.traverse((node) => {
    const mesh = node as Mesh;
    if (mesh.isMesh) mesh.material = Array.isArray(mesh.material) ? mesh.material.map((m: Material) => m.clone()) : mesh.material.clone();
  });
  return copy;
}
