import ReactThreeTestRenderer from "@react-three/test-renderer";
import { describe, expect, it, vi } from "vitest";
import type { Object3D } from "three";
import { fixtures } from "../api/fixtures";
import { ModelLayer } from "./ModelLayer";
import { fixtureModel } from "./testModel";

const parts = fixtures.revision3Parts.parts;
const layer = { parts, projectId: "proj-1", revisionNumber: 3 };
const noop = () => {};
type Renderer = Awaited<ReturnType<typeof ReactThreeTestRenderer.create>>;
const geometries = (r: Renderer) => r.scene.findAllByType("Mesh").map((m) => (m.instance as unknown as { geometry: { type: string } }).geometry.type);
const nextTick = () => new Promise((resolve) => setTimeout(resolve, 0));

describe("ModelLayer", () => {
  it("[WEB-FRONTEND-111.S1] a 503 falls back to boxes that still select by part id, with no alert", async () => {
    const onSelect = vi.fn();
    const loadModel = vi.fn(() => Promise.resolve(null));
    const renderer = await ReactThreeTestRenderer.create(
      <ModelLayer layer={layer} loadModel={loadModel} selectedId={null} onSelect={onSelect} onClear={noop} />,
    );
    await ReactThreeTestRenderer.act(nextTick);
    expect(loadModel).toHaveBeenCalledWith("proj-1", 3);
    expect(geometries(renderer)).toEqual(["BoxGeometry", "BoxGeometry", "BoxGeometry"]);
    await renderer.fireEvent(renderer.scene.findByProps({ name: "P-002" }), "click");
    expect(onSelect).toHaveBeenCalledWith("P-002");
    expect(document.querySelector('[role="alert"]')).toBeNull();
  });

  it("[WEB-FRONTEND-111.S2] boxes while loading, the GLB scene once it is ready", async () => {
    const model = await fixtureModel();
    let resolve: (m: Object3D) => void = noop;
    const loadModel = () => new Promise<Object3D | null>((r) => (resolve = r));
    const renderer = await ReactThreeTestRenderer.create(
      <ModelLayer layer={layer} loadModel={loadModel} selectedId={null} onSelect={noop} onClear={noop} />,
    );
    expect(geometries(renderer)).toEqual(["BoxGeometry", "BoxGeometry", "BoxGeometry"]);
    await ReactThreeTestRenderer.act(async () => {
      resolve(model);
      await nextTick();
    });
    expect(geometries(renderer)).toEqual(["BufferGeometry", "BufferGeometry", "BufferGeometry"]);
  });
});
