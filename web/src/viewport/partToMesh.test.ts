import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Part } from "../api/types";
import { partToMesh } from "./partToMesh";
import { sceneTheme } from "./sceneTheme";

const part: Part = {
  id: "P-001",
  name: "Shelf",
  kind: "box",
  size_mm: [600, 18, 300],
  position_mm: [0, 450, 0],
  rotation_deg: [0, 90, 0],
  material: "oak",
  color: "#B98A4E",
};

describe("partToMesh", () => {
  it("[WEB-FRONTEND-009.S1] maps millimetres to metres, degrees to radians and keeps the colour", () => {
    const mesh = partToMesh(part);
    expect(mesh.size).toEqual([0.6, 0.018, 0.3]);
    expect(mesh.position).toEqual([0, 0.45, 0]);
    expect(mesh.rotation[0]).toBe(0);
    expect(mesh.rotation[1]).toBeCloseTo(Math.PI / 2, 10);
    expect(mesh.rotation[2]).toBe(0);
    expect(mesh.color).toBe("#B98A4E");
  });

  it("[WEB-FRONTEND-009.S4] kinds map to shapes with the same placement mapping", () => {
    const cylinder = partToMesh({ ...part, kind: "cylinder", size_mm: [40, 300, 40] });
    const leg = partToMesh({ ...part, kind: "tapered_leg", size_mm: [60, 600, 60], taper_ratio: 0.5 });
    expect(cylinder).toMatchObject({ kind: "cylinder", size: [0.04, 0.3, 0.04], position: [0, 0.45, 0], taper: 1 });
    expect(leg).toMatchObject({ kind: "tapered_leg", size: [0.06, 0.6, 0.06], position: [0, 0.45, 0], taper: 0.5 });
    expect(leg.rotation[1]).toBeCloseTo(Math.PI / 2, 10);
    expect(partToMesh(part)).toMatchObject({ kind: "box", taper: 1 });
  });

  it("[WEB-FRONTEND-071.S1] the mesh spec and the token carry the lock", () => {
    expect(partToMesh({ ...part, locked: true }).locked).toBe(true);
    expect(partToMesh(part).locked).toBe(false);
    const tokens = readFileSync("src/styles/tokens.css", "utf8");
    expect(tokens).toMatch(/--lock:\s*#5C5347/);
    expect(sceneTheme.lock).toBe("#5C5347");
  });
});
