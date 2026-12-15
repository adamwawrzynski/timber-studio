// Test-only: the backend's GLB for the three fixture parts, parsed once through the production loader.
import { readFileSync } from "node:fs";
import type { Object3D } from "three";
import { clearModelCache, loadRevisionModel } from "./modelCache";

export const glbBytes = (): ArrayBuffer => {
  const glb = readFileSync("src/api/fixtures/model.3-parts.glb"); // cwd = web/
  const copy = new ArrayBuffer(glb.length); // the test realm's own ArrayBuffer: GLTFLoader tests instanceof
  new Uint8Array(copy).set(glb);
  return copy;
};

export async function fixtureModel(): Promise<Object3D> {
  clearModelCache();
  const model = await loadRevisionModel("proj-1", 3, () => Promise.resolve({ ok: true, status: 200, arrayBuffer: async () => glbBytes() } as Response));
  if (!model) throw new Error("fixture GLB did not parse");
  return model;
}
