import { describe, expect, it } from "vitest";
import type { Part } from "../api/types";
import { partToMesh } from "./partToMesh";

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
});
