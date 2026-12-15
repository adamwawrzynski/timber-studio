import ReactThreeTestRenderer from "@react-three/test-renderer";
import type { Material, Mesh } from "three";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { GlbScene } from "./GlbScene";
import { fixtureModel } from "./testModel";

let model: Awaited<ReturnType<typeof fixtureModel>>;
beforeAll(async () => {
  model = await fixtureModel();
});

type Renderer = Awaited<ReturnType<typeof ReactThreeTestRenderer.create>>;
// Primitives carry the loaded node's own props, so nodes are found by the three.js object name.
const node = (r: Renderer, name: string) => r.scene.findAll((n) => n.type === "Mesh" && n.instance.name === name)[0]!;

const outlined = (renderer: Renderer) =>
  renderer.scene
    .findAllByType("Mesh")
    .filter((m) => m.allChildren.some((c) => c.type === "LineSegments2"))
    .map((m) => m.instance.name as string);

describe("GlbScene", () => {
  it("[WEB-FRONTEND-110.S2] clicking a node selects its part, clicking away clears", async () => {
    const onSelect = vi.fn();
    const onClear = vi.fn();
    const renderer = await ReactThreeTestRenderer.create(<GlbScene model={model} selectedId={null} onSelect={onSelect} onClear={onClear} />);
    await renderer.fireEvent(node(renderer, "P-002"), "click");
    expect(onSelect).toHaveBeenCalledWith("P-002");
    await renderer.fireEvent(renderer.scene.children[0]!, "pointerMissed");
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("[WEB-FRONTEND-110.S3] hover and selection are outlined, and only those", async () => {
    const noop = () => {};
    const renderer = await ReactThreeTestRenderer.create(<GlbScene model={model} selectedId="P-003" onSelect={noop} onClear={noop} />);
    expect(outlined(renderer)).toEqual(["P-003"]);
    await renderer.fireEvent(node(renderer, "P-001"), "pointerOver");
    expect(outlined(renderer).sort()).toEqual(["P-001", "P-003"]);
    await renderer.fireEvent(node(renderer, "P-001"), "pointerOut");
    expect(outlined(renderer)).toEqual(["P-003"]);
  });

  it("[WEB-FRONTEND-071.S3] a locked node gets the dashed lock outline", async () => {
    const noop = () => {};
    const renderer = await ReactThreeTestRenderer.create(<GlbScene model={model} selectedId={null} onSelect={noop} onClear={noop} lockedIds={new Set(["P-002"])} />);
    expect(outlined(renderer)).toEqual(["P-002"]);
  });

  it("[WEB-FRONTEND-113.S1] opacity reaches the materials and a non-interactive scene ignores clicks", async () => {
    const onSelect = vi.fn();
    const materials = (r: Renderer) =>
      r.scene.findAllByType("Mesh").map((m) => (m.instance as Mesh).material as Material);
    const renderer = await ReactThreeTestRenderer.create(<GlbScene model={model} selectedId={null} onSelect={onSelect} onClear={() => {}} opacity={0.4} interactive={false} />);
    expect(materials(renderer).every((m) => m.transparent && m.opacity === 0.4)).toBe(true);
    await renderer.fireEvent(node(renderer, "P-001"), "click");
    expect(onSelect).not.toHaveBeenCalled();
    await renderer.update(<GlbScene model={model} selectedId={null} onSelect={onSelect} onClear={() => {}} opacity={1} />);
    expect(materials(renderer).every((m) => !m.transparent && m.opacity === 1)).toBe(true);
  });
});
