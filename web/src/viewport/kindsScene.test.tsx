import ReactThreeTestRenderer from "@react-three/test-renderer";
import type { Mesh } from "three";
import { describe, expect, it } from "vitest";
import { fixtures } from "../api/fixtures";
import type { Part } from "../api/types";
import { PartsScene } from "./PartsScene";

const base = fixtures.revision3Parts.parts[0]!;
const noop = () => {};

describe("scene shapes", () => {
  it("draws cylinders, tapered legs and locked parts without error", async () => {
    const parts: Part[] = [
      { ...base, id: "P-001", kind: "cylinder", size_mm: [40, 300, 40] },
      { ...base, id: "P-002", kind: "tapered_leg", size_mm: [60, 600, 60], taper_ratio: 0.5 },
      { ...base, id: "P-003", locked: true },
    ];
    const renderer = await ReactThreeTestRenderer.create(<PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} />);
    const meshes = renderer.scene.findAllByType("Mesh");
    expect(meshes).toHaveLength(3);
    expect(meshes.map((m) => (m.instance as Mesh).geometry.type)).toEqual(["CylinderGeometry", "CylinderGeometry", "BoxGeometry"]);
    const [, leg, locked] = meshes;
    expect(leg!.instance.scale.toArray()).toEqual([0.06, 0.6, 0.06]);
    expect(locked!.allChildren.some((c) => c.type === "LineSegments2")).toBe(true);
  });
});
