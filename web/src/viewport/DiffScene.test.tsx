import ReactThreeTestRenderer from "@react-three/test-renderer";
import type { Mesh } from "three";
import { describe, expect, it } from "vitest";
import { fixtures } from "../api/fixtures";
import type { Part } from "../api/types";
import { diffOverlay } from "../history/overlay";
import { DiffScene } from "./DiffScene";

const base = fixtures.revision3Parts.parts[0]!;
const part = (id: string): Part => ({ ...base, id });

describe("diff scene", () => {
  it("outlines added solid, removed dashed, modified dotted and mutes unchanged parts", async () => {
    const diff = { from: 1, to: 2, added: ["ADD"], removed: ["REM"], modified: [{ part_id: "MOD", fields: ["size_mm"] }], requirements_preserved: null };
    const overlay = diffOverlay([part("REM"), part("MOD"), part("SAME")], [part("ADD"), part("MOD"), part("SAME")], diff);
    const renderer = await ReactThreeTestRenderer.create(<DiffScene overlay={overlay} />);
    const meshes = Object.fromEntries(renderer.scene.findAllByType("Mesh").map((m) => [m.instance.name, m]));
    expect(Object.keys(meshes).sort()).toEqual(["ADD", "MOD", "REM", "SAME"]);
    const line = (id: string) => meshes[id]!.allChildren.find((c) => c.type === "LineSegments2")?.instance as unknown as { material: { dashed: boolean; dashSize: number; gapSize: number } } | undefined;
    expect(line("ADD")!.material.dashed).toBe(false);
    expect(line("REM")!.material.dashed).toBe(true);
    expect(line("MOD")!.material.dashed).toBe(true);
    expect(line("REM")!.material.dashSize).toBeGreaterThan(line("MOD")!.material.dashSize); // dashes vs dots
    expect(line("SAME")).toBeUndefined();
    const opacity = (id: string) => ((meshes[id]!.instance as Mesh).material as { opacity: number }).opacity;
    expect(opacity("SAME")).toBeLessThan(1);
    expect(opacity("ADD")).toBe(1);
  });
});
